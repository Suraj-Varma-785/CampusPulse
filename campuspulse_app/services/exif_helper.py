"""
CampusPulse - Safe Image Upload & EXIF Geospatial Extraction Helper
Enforces MIME validation, size limits, random safe filenames,
and extracts EXIF GPS metadata using Pillow.
"""

import os
import secrets
from pathlib import Path
from django.conf import settings
from PIL import Image, ExifTags

class ImageUploadHelper:

    ALLOWED_MIMES = {'image/jpeg', 'image/png', 'image/webp'}
    MIME_TO_EXT = {
        'image/jpeg': 'jpg',
        'image/png': 'png',
        'image/webp': 'webp'
    }

    @classmethod
    def process_upload(cls, uploaded_file, sub_dir: str = 'photos') -> dict:
        if not uploaded_file:
            return {'success': False, 'error': 'No file was uploaded.'}

        max_size = getattr(settings, 'MAX_UPLOAD_SIZE', 5 * 1024 * 1024)
        if uploaded_file.size > max_size:
            return {'success': False, 'error': 'Uploaded file exceeds the maximum limit of 5MB.'}

        # Validate with Pillow
        try:
            image = Image.open(uploaded_file)
            image_format = image.format.lower() if image.format else ''
            format_to_mime = {
                'jpeg': 'image/jpeg',
                'jpg': 'image/jpeg',
                'png': 'image/png',
                'webp': 'image/webp',
            }
            mime = format_to_mime.get(image_format)
            if not mime or mime not in cls.ALLOWED_MIMES:
                return {'success': False, 'error': 'Invalid file format. Only JPG, PNG, and WebP images are permitted.'}
        except Exception:
            return {'success': False, 'error': 'Uploaded file is not a valid image.'}

        ext = cls.MIME_TO_EXT.get(mime, 'jpg')

        # Extract EXIF GPS data if available
        gps_data = cls.extract_gps_coordinates(image)

        # Generate safe random filename
        safe_basename = f"{secrets.token_hex(16)}.{ext}"
        target_dir = Path(settings.MEDIA_ROOT) / sub_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        target_path = target_dir / safe_basename
        relative_path = f"{sub_dir}/{safe_basename}"

        try:
            uploaded_file.seek(0)
            with open(target_path, 'wb+') as destination:
                for chunk in uploaded_file.chunks():
                    destination.write(chunk)
        except Exception as e:
            return {'success': False, 'error': f"Failed to save image to server storage: {str(e)}"}

        original_name = Path(uploaded_file.name).stem

        return {
            'success': True,
            'file_path': relative_path,
            'original_name': original_name,
            'latitude': gps_data['latitude'],
            'longitude': gps_data['longitude'],
            'has_gps': gps_data['has_gps'],
            'error': None
        }

    @classmethod
    def extract_gps_coordinates(cls, pil_image) -> dict:
        result = {'latitude': None, 'longitude': None, 'has_gps': False}

        try:
            exif_raw = pil_image._getexif()
            if not exif_raw:
                return result

            gps_info = {}
            for tag_id, value in exif_raw.items():
                tag_name = ExifTags.TAGS.get(tag_id)
                if tag_name == 'GPSInfo':
                    for t, val in value.items():
                        sub_tag = ExifTags.GPSTAGS.get(t, t)
                        gps_info[sub_tag] = val

            if not gps_info:
                return result

            lat_val = gps_info.get('GPSLatitude')
            lat_ref = gps_info.get('GPSLatitudeRef')
            lon_val = gps_info.get('GPSLongitude')
            lon_ref = gps_info.get('GPSLongitudeRef')

            if lat_val and lat_ref and lon_val and lon_ref:
                lat = cls._convert_to_degrees(lat_val)
                if lat_ref.upper() == 'S':
                    lat = -lat

                lon = cls._convert_to_degrees(lon_val)
                if lon_ref.upper() == 'W':
                    lon = -lon

                result['latitude'] = round(lat, 8)
                result['longitude'] = round(lon, 8)
                result['has_gps'] = True
        except Exception:
            pass

        return result

    @staticmethod
    def _convert_to_degrees(val):
        d0, d1, d2 = val[0], val[1], val[2]
        d = float(d0)
        m = float(d1) / 60.0
        s = float(d2) / 3600.0
        return d + m + s
