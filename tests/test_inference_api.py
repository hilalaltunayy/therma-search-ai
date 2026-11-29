"""Fake-model contract/integration tests. No torch, trained weights or detection accuracy measured."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from src.api.app import create_app, Settings, MAX_REQUEST_BYTES
from src.api.images import decode_image, ApiProblem, MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS
from src.data.audit import file_digest


class Tensor:
    def __init__(self, values): self.values=values
    def cpu(self): return self
    def tolist(self): return self.values


class FakeDetector:
    """SYNTHETIC geometry only; explicit YOLO11s metadata stub, no model performance."""
    names={0:'Person'}
    model=SimpleNamespace(yaml={'scale':'s','yaml_file':'yolo11s.yaml'})
    def __init__(self, empty=False, fail=False):
        self.calls=[];self.empty=empty;self.fail=fail;self.active=0;self.peak_active=0
    def to(self,device):
        self.device=device
        return self
    def predict(self,**kwargs):
        self.calls.append(kwargs)
        if self.fail: raise RuntimeError('private server path /secret/checkpoint.pt')
        self.active+=1;self.peak_active=max(self.peak_active,self.active);time.sleep(.002)
        image=kwargs['source'];w,h=image.size
        boxes=[] if self.empty or kwargs['conf']>.9 else [[w*.1,h*.2,w*.5,h*.8]]
        self.active-=1
        return [SimpleNamespace(orig_shape=(h,w),names=self.names,boxes=SimpleNamespace(
            xyxy=Tensor(boxes),conf=Tensor([.9]*len(boxes)),cls=Tensor([0]*len(boxes))))]


def image_bytes(size=(100,60),fmt='PNG',orientation=None):
    image=Image.new('RGB',size,(50,100,150));stream=BytesIO()
    if orientation:
        exif=image.getexif();exif[274]=orientation;image.save(stream,format=fmt,exif=exif)
    else: image.save(stream,format=fmt)
    return stream.getvalue()


class InferenceApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'best.pt';self.path.write_bytes(b'SYNTHETIC NOT A MODEL')
        self.model=FakeDetector();self.loads=[]
        def load(path): self.loads.append(path);return self.model
        self.client=self.enterContext(TestClient(create_app(Settings(self.path),model_loader=load)))

    def post(self,content=None,mime='image/png',name='sample.png',**kwargs):
        return self.client.post('/api/v1/detections',files={'image':(name,image_bytes() if content is None else content,mime)},**kwargs)

    def problem(self,response,status,code):
        self.assertEqual(response.status_code,status,response.text)
        body=response.json();self.assertEqual(set(body),{'error'})
        self.assertEqual(set(body['error']),{'code','message','retryable','details'})
        self.assertEqual(body['error']['code'],code)
        self.assertNotIn(str(self.path),response.text);self.assertNotIn('/secret/',response.text)

    def test_lifespan_loads_once_real_hash_and_measured_time(self):
        before=file_digest(self.path)
        for _ in range(2):
            response=self.post();self.assertEqual(response.status_code,200,response.text);r=response.json()
            self.assertEqual(r['schema_version'],'1.0');self.assertEqual(r['image'],{'width':100,'height':60})
            self.assertEqual(r['detections'][0]['bbox_xyxy'],[10,12,50,48])
            self.assertEqual(r['metadata']['model']['sha256'],before)
            self.assertEqual(r['metadata']['model']['version'],'sha256:'+before)
            self.assertTrue(r['metadata']['timing']['measured']);self.assertGreater(r['metadata']['timing']['processing_ms'],0)
        self.assertEqual(len(self.loads),1);self.assertEqual(file_digest(self.path),before)
        self.assertEqual(self.model.calls[0]['conf'],.25);self.assertEqual(self.model.calls[0]['imgsz'],640)
        self.assertEqual(self.model.calls[0]['iou'],.7);self.assertEqual(self.model.calls[0]['max_det'],300)

    def test_empty_is_success_and_threshold_is_used(self):
        r=self.post(data={'confidence':'.95'}).json()
        self.assertEqual(r['detections'],[]);self.assertEqual(r['metadata']['confidence_threshold'],.95)

    def test_invalid_missing_extra_and_duplicate_inputs(self):
        for value in ('nan','inf','-.1','1.1','bad',''):
            with self.subTest(value=value): self.problem(self.post(data={'confidence':value}),422,'invalid_request')
        self.problem(self.client.post('/api/v1/detections',json={'image':'/server/path.png'}),422,'invalid_request')
        self.problem(self.post(data={'checkpoint':'/secret/model.pt'}),422,'invalid_request')
        self.problem(self.client.post('/api/v1/detections',files=[('image',('a.png',image_bytes(),'image/png')),('image',('b.png',image_bytes(),'image/png'))]),422,'invalid_request')
        self.problem(self.client.post('/api/v1/detections',files={'file':('x.png',image_bytes(),'image/png')}),422,'invalid_request')
        self.problem(self.client.post('/api/v1/detections',files={'image':('x.png',image_bytes(),'image/png'),'confidence':(None,'.2')},data={'confidence':'.5'}),422,'invalid_request')

    def test_actual_content_type_truncated_empty_and_weights_rejected(self):
        self.problem(self.post(b'NOT AN IMAGE'),422,'media_decode_failed')
        self.problem(self.post(b''),422,'media_decode_failed')
        self.problem(self.post(image_bytes(fmt='JPEG')[:100],mime='image/jpeg'),422,'media_decode_failed')
        self.problem(self.post(image_bytes(fmt='JPEG'),mime='image/png'),415,'unsupported_media_type')
        self.problem(self.post(image_bytes(fmt='GIF')),415,'unsupported_media_type')
        self.problem(self.post(image_bytes(),mime='image/png',name='best.pt'),415,'unsupported_media_type')
        self.problem(self.post(b'SYNTHETIC WEIGHTS',mime='application/octet-stream',name='best.pt'),415,'unsupported_media_type')
        self.assertEqual(self.post(image_bytes(fmt='JPEG'),mime='image/jpeg',name='../../untrusted.jpg').status_code,200)
        self.assertFalse((Path(self.tmp.name)/'untrusted.jpg').exists())

    def test_upload_bytes_and_multipart_envelope_limits(self):
        self.problem(self.post(b'x'*(MAX_IMAGE_BYTES+1)),413,'file_too_large')
        self.problem(self.client.post('/api/v1/detections',content=b'x'*(MAX_REQUEST_BYTES+1),headers={'Content-Type':'multipart/form-data; boundary=x','Origin':'http://localhost:3000'}),413,'file_too_large')
        response=self.client.post('/api/v1/detections',content=(b'x'*1024 for _ in range(MAX_REQUEST_BYTES//1024+2)),headers={'Content-Type':'multipart/form-data; boundary=x'})
        self.problem(response,413,'file_too_large')
        # Boundary check without storing a giant valid file in the repository.
        content=image_bytes()+b'\x00'*(MAX_IMAGE_BYTES-len(image_bytes()))
        self.assertEqual(self.post(content).status_code,200)

    def test_pixels_before_full_decode_and_boundary(self):
        # Small compressed grayscale input: no 25M RGB fake model inference needed.
        stream=BytesIO();Image.new('1',(5001,5000)).save(stream,format='PNG')
        self.problem(self.post(stream.getvalue()),413,'pixel_limit_exceeded')
        stream=BytesIO();Image.new('1',(5000,5000)).save(stream,format='PNG')
        image,_=decode_image(stream.getvalue(),'image/png');self.assertEqual(image.size,(5000,5000));image.close()
        with patch('src.api.images.MAX_IMAGE_PIXELS',6000):
            decoded,_=decode_image(image_bytes((100,60)),'image/png');self.assertEqual(decoded.size,(100,60));decoded.close()
            with self.assertRaises(ApiProblem): decode_image(image_bytes((101,60)),'image/png')

    def test_all_EXIF_orientations_RGB_dimensions_and_pixel_transform(self):
        # Lossless PNG with asymmetric pixels catches mirrored as well as rotated EXIF.
        for orientation in range(1,9):
            content=image_bytes((12,8),orientation=orientation)
            response=self.post(content);self.assertEqual(response.status_code,200,response.text)
            expected=(8,12) if orientation>=5 else (12,8)
            self.assertEqual(response.json()['image'],{'width':expected[0],'height':expected[1]})
            self.assertEqual(response.json()['metadata']['exif_orientation_applied'],orientation)
        image=Image.new('RGB',(3,2));image.putpixel((0,0),(255,0,0))
        exif=image.getexif();exif[274]=6;stream=BytesIO();image.save(stream,format='PNG',exif=exif)
        result,_=decode_image(stream.getvalue(),'image/png');self.assertEqual(result.getpixel((1,0)),(255,0,0))
        result.close()

    def test_alpha_composites_black_and_grayscale_is_RGB(self):
        stream=BytesIO();Image.new('RGBA',(2,2),(255,0,0,0)).save(stream,format='PNG')
        image,_=decode_image(stream.getvalue(),'image/png');self.assertEqual(image.getpixel((0,0)),(0,0,0));image.close()
        stream=BytesIO();Image.new('L',(2,2),77).save(stream,format='PNG')
        image,_=decode_image(stream.getvalue(),'image/png');self.assertEqual(image.getpixel((0,0)),(77,77,77));image.close()

    def test_health_capabilities_openapi_and_no_jobs(self):
        self.assertEqual(self.client.get('/api/v1/health').json()['model_loaded'],True)
        cap=self.client.get('/api/v1/capabilities').json();self.assertEqual(cap['limits']['max_image_pixels'],MAX_IMAGE_PIXELS)
        self.assertFalse(cap['limits']['video_supported']);self.assertEqual(cap['classes'],{'0':'Person'})
        paths=self.client.get('/openapi.json').json()['paths'];self.assertEqual(set(paths),{'/api/v1/health','/api/v1/capabilities','/api/v1/detections'})
        schema=self.client.get('/openapi.json').json();body=schema['paths']['/api/v1/detections']['post']['requestBody']
        self.assertIn('multipart/form-data',body['content']);self.assertEqual(self.client.get('/docs').status_code,200)
        self.problem(self.client.get('/api/v1/jobs/abc'),404,'not_found');self.problem(self.client.get('/api/v1/detections'),405,'method_not_allowed')

    def test_missing_or_invalid_model_is_unavailable_never_fake(self):
        for path,loader in [(self.path.parent/'missing.pt',lambda p:FakeDetector()),(self.path,lambda p:SimpleNamespace(names={0:'Car'}))]:
            with TestClient(create_app(Settings(path),model_loader=loader)) as client:
                self.problem(client.get('/api/v1/health'),503,'model_unavailable')
                self.assertIsNone(client.get('/api/v1/capabilities').json()['model'])
                self.problem(client.post('/api/v1/detections',files={'image':('x.png',image_bytes(),'image/png')}),503,'model_unavailable')

    def test_inference_failure_is_sanitized_not_empty_success(self):
        self.model.fail=True;self.problem(self.post(),500,'inference_failed')
        self.model.fail=False
        self.assertEqual(self.post().status_code,200)

    def test_out_of_bounds_wrong_class_and_nonfinite_model_output_fail_closed(self):
        for box,score,category in [([0,0,101,30],.9,0),([10,10,5,20],.9,0),([0,0,10,20],float('nan'),0),([0,0,10,20],.9,1)]:
            result=SimpleNamespace(orig_shape=(60,100),names={0:'Person'},boxes=SimpleNamespace(xyxy=Tensor([box]),conf=Tensor([score]),cls=Tensor([category])))
            with patch.object(self.model,'predict',return_value=[result]):
                self.problem(self.post(),500,'inference_failed')

    def test_concurrent_calls_use_one_predictor_at_a_time(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.post().status_code,range(8)))
        self.assertEqual(results,[200]*8);self.assertEqual(self.model.peak_active,1)

    def test_CORS_explicit_origins_and_error_responses(self):
        response=self.client.options('/api/v1/detections',headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type'})
        self.assertEqual(response.status_code,200);self.assertEqual(response.headers['access-control-allow-origin'],'http://localhost:3000')
        self.assertNotIn('access-control-allow-credentials',response.headers)
        denied=self.client.options('/api/v1/detections',headers={'Origin':'http://evil.invalid','Access-Control-Request-Method':'POST'})
        self.assertEqual(denied.status_code,400);self.assertNotIn('access-control-allow-origin',denied.headers)
        bad=self.post(b'bad',headers={'Origin':'http://localhost:3000'})
        self.assertEqual(bad.headers['access-control-allow-origin'],'http://localhost:3000')
        with patch.dict('os.environ',{'THERMA_CORS_ORIGINS':'*'}):
            with self.assertRaises(ValueError): Settings.from_env()
