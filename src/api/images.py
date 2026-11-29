"""Bounded JPEG/PNG decoding in a documented, EXIF-oriented display pixel space."""
from io import BytesIO
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
MIME_FORMATS = {'image/jpeg':'JPEG', 'image/png':'PNG'}


class ApiProblem(Exception):
    def __init__(self, status, code, message, *, retryable=False, details=None):
        super().__init__(message)
        self.status=status
        self.body={'error':{'code':code,'message':message,'retryable':retryable,'details':details or {}}}


def decode_image(content, mime_type):
    """Return RGB + applied EXIF orientation. No original upload is saved or mutated.

    Original coordinates mean full-resolution pixels AFTER EXIF transpose (not
    letterbox pixels). Alpha is composited on black, matching the preview stage.
    """
    if mime_type not in MIME_FORMATS:
        raise ApiProblem(415,'unsupported_media_type','Only JPEG and PNG are supported.')
    if not content: raise ApiProblem(422,'media_decode_failed','Image is empty.')
    if len(content)>MAX_IMAGE_BYTES:
        raise ApiProblem(413,'file_too_large','Image exceeds 10 MiB.',details={'max_image_bytes':MAX_IMAGE_BYTES})
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                if image.format!=MIME_FORMATS[mime_type]:
                    raise ApiProblem(415,'unsupported_media_type','Declared MIME type and decoded format differ.')
                if image.width*image.height>MAX_IMAGE_PIXELS:
                    raise ApiProblem(413,'pixel_limit_exceeded','Image exceeds 25 million pixels.',details={'max_image_pixels':MAX_IMAGE_PIXELS})
                if getattr(image,'n_frames',1)!=1:
                    raise ApiProblem(415,'unsupported_media_type','Animated images are outside the single-image API.')
                image.verify()
            with Image.open(BytesIO(content)) as image:
                orientation=image.getexif().get(274,1)
                if type(orientation) is not int or orientation not in range(1,9):
                    raise ApiProblem(422,'media_decode_failed','Invalid EXIF orientation.')
                image.load()
                oriented=ImageOps.exif_transpose(image)
                if 'A' in oriented.getbands() or 'transparency' in oriented.info:
                    rgba=oriented.convert('RGBA')
                    result=Image.new('RGBA',rgba.size,(0,0,0,255))
                    result.alpha_composite(rgba)
                    return result.convert('RGB'),orientation
                return oriented.convert('RGB'),orientation
    except ApiProblem:
        raise
    except (Image.DecompressionBombError,Image.DecompressionBombWarning):
        raise ApiProblem(413,'pixel_limit_exceeded','Image dimensions exceed the safe pixel limit.') from None
    except (UnidentifiedImageError,OSError,ValueError,SyntaxError,OverflowError):
        raise ApiProblem(422,'media_decode_failed','Image could not be decoded.') from None
