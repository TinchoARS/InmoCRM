"""Procesamiento de fotos de propiedades.

Por cada foto se guardan tres archivos:
- original: el archivo tal como llegó (alta calidad). Si es HEIC/HEIF se convierte a JPEG de alta
  calidad, porque los navegadores no lo muestran.
- large: WebP de hasta 1600 px de lado, para el detalle.
- thumb: WebP de hasta 480 px de lado, para listas y grillas en el celular.

Las variantes se rotan según el EXIF y no llevan metadatos (sin GPS).
El formato se detecta por el contenido, no por la extensión ni el content-type: iOS a veces manda
archivos `.heic` que en realidad son JPEG.
"""

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

register_heif_opener()

# Cubre cámaras de hasta ~108 MP. Más que eso consume demasiada memoria al procesar.
MAX_PIXELS = 110_000_000
# Pillow solo avisa por encima de este valor y corta en el doble: el límite real se aplica abajo,
# leyendo las dimensiones del encabezado antes de decodificar.
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

ORIGINAL_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}
HEIF_FORMATS = {"HEIF", "HEIC", "AVIF"}

VARIANTS = {"large": (1600, 82), "thumb": (480, 75)}


class ImageProcessingError(ValueError):
    pass


@dataclass
class ProcessedImage:
    original: bytes
    original_content_type: str
    original_ext: str
    width: int
    height: int
    variants: dict[str, bytes]


def _to_webp(image: Image.Image, max_side: int, quality: int) -> bytes:
    variant = image.copy()
    variant.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    variant.save(buffer, format="WEBP", quality=quality, method=4)
    return buffer.getvalue()


def process_image(data: bytes) -> ProcessedImage:
    try:
        with Image.open(BytesIO(data)) as source:
            fmt = (source.format or "").upper()
            if fmt not in ORIGINAL_FORMATS and fmt not in HEIF_FORMATS:
                raise ImageProcessingError("Formato no soportado: usá JPG, PNG, WEBP o HEIC")
            width, height = source.size
            if width * height > MAX_PIXELS:
                raise ImageProcessingError("La imagen tiene demasiados píxeles")
            source.load()
            image = ImageOps.exif_transpose(source)
    except Image.DecompressionBombError as exc:
        raise ImageProcessingError("La imagen tiene demasiados píxeles") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ImageProcessingError("El archivo no es una imagen válida") from exc

    has_alpha = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
    image = image.convert("RGBA" if has_alpha else "RGB")

    if fmt in HEIF_FORMATS:
        buffer = BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=92, optimize=True)
        original, content_type, ext = buffer.getvalue(), "image/jpeg", "jpg"
    else:
        content_type, ext = ORIGINAL_FORMATS[fmt]
        original = data

    variants = {name: _to_webp(image, side, quality) for name, (side, quality) in VARIANTS.items()}
    return ProcessedImage(
        original=original,
        original_content_type=content_type,
        original_ext=ext,
        width=image.width,
        height=image.height,
        variants=variants,
    )
