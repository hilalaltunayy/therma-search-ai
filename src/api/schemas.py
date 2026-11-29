"""HTTP wire schema: docs/inference_api_contract.md (not the UI's internal view types)."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)


class ImageSize(StrictModel):
    width:int=Field(gt=0)
    height:int=Field(gt=0)


class Detection(StrictModel):
    bbox_xyxy:tuple[float,float,float,float]
    confidence:float=Field(ge=0,le=1)
    class_id:Literal[0]
    class_name:Literal['Person']


class ModelIdentity(StrictModel):
    name:Literal['yolo11s']='yolo11s'
    version:str
    sha256:str=Field(pattern=r'^[a-f0-9]{64}$')


class Timing(StrictModel):
    processing_ms:float=Field(ge=0)
    measured:Literal[True]=True


class Metadata(StrictModel):
    request_id:str
    provenance:Literal['model']='model'
    model:ModelIdentity
    timing:Timing
    confidence_threshold:float=Field(ge=0,le=1)
    imgsz:Literal[640]=640
    nms_iou:Literal[0.7]=0.7
    max_det:Literal[300]=300
    coordinate_space:Literal['exif_oriented_original_pixels']='exif_oriented_original_pixels'
    exif_orientation_applied:int=Field(ge=1,le=8)


class DetectionResponse(StrictModel):
    schema_version:Literal['1.0']='1.0'
    image:ImageSize
    detections:list[Detection]
    metadata:Metadata


class Capabilities(StrictModel):
    schema_version:Literal['1.0']='1.0'
    api_version:Literal['v1']='v1'
    provenance:Literal['model']='model'
    model:ModelIdentity|None
    classes:dict[str,str]={'0':'Person'}
    limits:dict
    inference:dict


class Health(StrictModel):
    schema_version:Literal['1.0']='1.0'
    status:Literal['ok']='ok'
    model_loaded:Literal[True]=True
    model:ModelIdentity


class ErrorInfo(StrictModel):
    code:str
    message:str
    retryable:bool
    details:dict


class ErrorResponse(StrictModel):
    error:ErrorInfo
