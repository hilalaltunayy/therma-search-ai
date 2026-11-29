"""uvicorn src.api.app:create_app --factory --host 127.0.0.1 --port 8000

Model is loaded once per process lifespan, from operator configuration only.
No training, weights download, client filesystem paths, video, jobs or upload retention.
"""
from contextlib import asynccontextmanager
from dataclasses import dataclass
import logging
import math
import os
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Annotated
import uuid

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from src.data.audit import file_digest
from src.evaluation.inference import load_person_detector, predict_person
from .images import ApiProblem, decode_image, MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS
from .schemas import Capabilities, DetectionResponse, ErrorResponse, Health

LOG=logging.getLogger(__name__)
MAX_REQUEST_BYTES=MAX_IMAGE_BYTES+64*1024  # bounded multipart envelope allowance
ERRORS={status:{'model':ErrorResponse} for status in (400,404,405,413,415,422,500,503)}


@dataclass(frozen=True)
class Settings:
    checkpoint:Path|None=None
    device:str='cpu'
    cors_origins:tuple[str,...]=('http://localhost:3000',)

    def __post_init__(self):
        if '*' in self.cors_origins: raise ValueError('Use explicit CORS origins, not wildcard.')
        if self.device not in ('cpu','0'): raise ValueError('Device must be cpu or 0.')

    @classmethod
    def from_env(cls):
        raw=os.environ.get('THERMA_CHECKPOINT')
        origins=tuple(o.strip() for o in os.environ.get('THERMA_CORS_ORIGINS','http://localhost:3000').split(',') if o.strip())
        if '*' in origins: raise ValueError('Use explicit CORS origins, not wildcard.')
        device=os.environ.get('THERMA_DEVICE','cpu')
        if device not in ('cpu','0'): raise ValueError('THERMA_DEVICE must be cpu or 0 (first CUDA GPU).')
        return cls(Path(raw).expanduser().resolve() if raw else None,device,origins)


class JsonCORS(CORSMiddleware):
    def preflight_response(self, request_headers):
        response=super().preflight_response(request_headers)
        if response.status_code==400:
            headers={k:v for k,v in response.headers.items() if k not in ('content-length','content-type')}
            return JSONResponse(ApiProblem(400,'invalid_request','CORS request is not allowed.').body,status_code=400,headers=headers)
        return response


class BodyLimit:
    """Bound ASGI bytes BEFORE multipart parsing/spooling, including chunked requests.

    Buffers at most the small request envelope limit; multipart then owns/closes
    its temporary UploadFile. Deployment concurrency limits are configured separately.
    """
    def __init__(self, app): self.app=app

    async def __call__(self, scope, receive, send):
        if scope['type']!='http' or scope.get('path')!='/api/v1/detections':
            return await self.app(scope,receive,send)
        chunks=[];size=0
        while True:
            message=await receive()
            if message['type']=='http.disconnect': return
            part=message.get('body',b'');size+=len(part)
            if size>MAX_REQUEST_BYTES:
                problem=ApiProblem(413,'file_too_large','Multipart request exceeds the upload envelope limit.',details={'max_request_bytes':MAX_REQUEST_BYTES})
                return await JSONResponse(problem.body,status_code=413)(scope,receive,send)
            chunks.append(part)
            if not message.get('more_body',False): break
        body=b''.join(chunks)
        supplied=False
        async def replay():
            nonlocal supplied
            if not supplied:
                supplied=True
                return {'type':'http.request','body':body,'more_body':False}
            return await receive()
        await self.app(scope,replay,send)


def create_app(settings=None, *, model_loader=None):
    """Factory with loader injection for fake-model tests; requests cannot select a loader/path."""
    settings=settings or Settings.from_env()
    loader=model_loader or load_person_detector
    state={'model':None,'identity':None}
    model_lock=Lock()

    @asynccontextmanager
    async def lifespan(app):
        try:
            path=settings.checkpoint
            if path is None or not path.is_file() or path.suffix!='.pt':
                raise ValueError('A trusted local .pt checkpoint is required.')
            before=file_digest(path)
            model=await run_in_threadpool(loader,path)
            # The trusted local detector must actually be a YOLO11 small detection model.
            architecture=getattr(getattr(model,'model',None),'yaml',{})
            if (getattr(model,'names',None)!={0:'Person'} or architecture.get('scale')!='s'
                    or Path(str(architecture.get('yaml_file',''))).name not in ('yolo11.yaml','yolo11s.yaml')):
                raise ValueError('Expected a single-Person YOLO11s checkpoint.')
            model.to('cuda:0' if settings.device=='0' else 'cpu')
            if file_digest(path)!=before: raise ValueError('Checkpoint changed while loading.')
            state.update(model=model,identity={'name':'yolo11s','version':'sha256:'+before,'sha256':before})
        except Exception:
            LOG.exception('Trusted inference model unavailable at startup')
        yield
        state.update(model=None,identity=None)

    app=FastAPI(title='Therma Search AI · single-image inference',version='1.0',lifespan=lifespan)
    app.add_middleware(BodyLimit)

    @app.exception_handler(ApiProblem)
    async def api_problem(request,exc): return JSONResponse(exc.body,status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request,exc):
        # Never echo inputs, uploaded bytes, configured paths or exception internals.
        return JSONResponse(ApiProblem(422,'invalid_request','Invalid or missing image/confidence.').body,status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(request,exc):
        code={404:'not_found',405:'method_not_allowed',400:'invalid_request'}.get(exc.status_code,'invalid_request')
        return JSONResponse(ApiProblem(exc.status_code,code,'Request could not be accepted.').body,
                            status_code=exc.status_code,headers=exc.headers)

    @app.exception_handler(Exception)
    async def internal_error(request,exc):
        LOG.exception('Unhandled API error',exc_info=exc)
        return JSONResponse(ApiProblem(500,'internal_error','Unexpected server error.',retryable=True).body,status_code=500)

    def require_model():
        if state['model'] is None: raise ApiProblem(503,'model_unavailable','Configured model is unavailable.',retryable=True)

    @app.get('/api/v1/health',response_model=Health,responses=ERRORS)
    def health():
        require_model()
        return {'status':'ok','model_loaded':True,'model':state['identity']}

    @app.get('/api/v1/capabilities',response_model=Capabilities)
    def capabilities():
        return {'model':state['identity'],'limits':{'max_image_bytes':MAX_IMAGE_BYTES,'max_image_pixels':MAX_IMAGE_PIXELS,
                'image_mime_types':['image/jpeg','image/png'],'video_supported':False},
                'inference':{'confidence_default':.25,'imgsz':640,'nms_iou':.7,'max_det':300,
                             'coordinate_space':'exif_oriented_original_pixels','synchronous':True}}

    def infer(content,mime,confidence):
        with model_lock:
            start=perf_counter()
            image,orientation=decode_image(content,mime)
            try:
                result=predict_person(state['model'],image,confidence=confidence,imgsz=640,device=settings.device)
                if result['image']!={'width':image.width,'height':image.height}:
                    raise ValueError('Predictor returned a different original image size.')
                if len(result['detections'])>300:
                    raise ValueError('Predictor exceeded max_det.')
                if any(d['confidence']<confidence for d in result['detections']):
                    raise ValueError('Predictor ignored the confidence floor.')
            except Exception:
                LOG.exception('Inference failed')
                raise ApiProblem(500,'inference_failed','Model inference failed.',retryable=True) from None
            finally: image.close()
            return {**result,'metadata':{'request_id':uuid.uuid4().hex,'model':state['identity'],
                    'timing':{'processing_ms':(perf_counter()-start)*1000,'measured':True},
                    'confidence_threshold':confidence,'exif_orientation_applied':orientation}}

    @app.post('/api/v1/detections',response_model=DetectionResponse,responses=ERRORS)
    async def detections(request:Request,image:Annotated[UploadFile,File(description='One JPEG/PNG, up to 10 MiB and 25M pixels.')],
                         confidence:Annotated[float,Form(ge=0,le=1)]=.25):
        try:
            require_model()
            form=await request.form()
            if set(form)-{'image','confidence'} or len(form.getlist('image'))!=1 or len(form.getlist('confidence'))>1 or form.get('confidence')=='':
                raise ApiProblem(422,'invalid_request','Only one image and optional confidence are accepted.')
            if not math.isfinite(confidence): raise ApiProblem(422,'invalid_request','Confidence must be finite in [0,1].')
            if Path(image.filename or '').suffix.lower() not in ('.jpg','.jpeg','.png'):
                raise ApiProblem(415,'unsupported_media_type','JPEG/PNG filename extension required; checkpoint uploads are not accepted.')
            content=await image.read(MAX_IMAGE_BYTES+1)
            return await run_in_threadpool(infer,content,image.content_type,confidence)
        finally: await image.close()

    # Outer CORS also covers unexpected 500s handled by Starlette's outer error middleware.
    return JsonCORS(app,allow_origins=list(settings.cors_origins),allow_credentials=False,
                          allow_methods=['GET','POST'],allow_headers=['Content-Type'])
