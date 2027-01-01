"""Photo-only catalogue helpers; no pricing or stock mutations."""
import base64
from io import BytesIO
import warnings

from PIL import Image, ImageOps


def needs_product_photo(url):
    return not url or any(token in url.lower() for token in
                          ('placeholder', 'catalog-images', 'iconify', 'oneroot-icon'))


def encode_photo_upload(upload):
    if not upload or not upload.filename:
        raise ValueError('Choose a product photo first.')
    raw = upload.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise ValueError('Choose a photo smaller than 10 MB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as source:
                if source.format not in {'JPEG', 'PNG', 'WEBP'}:
                    raise ValueError('Use a JPG, PNG or WebP photo.')
                if source.width * source.height > 25_000_000:
                    raise ValueError('Choose a photo of 25 megapixels or less.')
                photo = ImageOps.exif_transpose(source).convert('RGB')
                photo.thumbnail((1200, 1200))
                output = BytesIO()
                photo.save(output, format='JPEG', quality=85)
    except (OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError('This photo could not be read. Use a JPG, PNG or WebP photo.') from None
    return 'data:image/jpeg;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
