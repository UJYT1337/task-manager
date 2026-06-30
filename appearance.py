import os
import re

ACCENT_PRESETS = {
    'blue': '#2267e7',
    'green': '#2ecc71',
    'teal': '#1abc9c',
    'purple': '#9b59b6',
    'red': '#e74c3c',
    'orange': '#e67e22',
    'pink': '#e84393',
}

BACKGROUND_PRESETS = {
    'default': {
        'label': 'Классика',
        'image': 'images/bg_test.jpg',
        'gradient': None,
    },
    'minimal': {
        'label': 'Без фото',
        'image': None,
        'gradient': None,
    },
    'ocean': {
        'label': 'Океан',
        'image': None,
        'gradient': 'linear-gradient(135deg, #0c1445 0%, #1a5276 50%, #0e6655 100%)',
    },
    'sunset': {
        'label': 'Закат',
        'image': None,
        'gradient': 'linear-gradient(135deg, #2c003e 0%, #8e2de2 40%, #ff6a00 100%)',
    },
    'forest': {
        'label': 'Лес',
        'image': None,
        'gradient': 'linear-gradient(135deg, #0b1f0e 0%, #1e4d2b 50%, #0d3d29 100%)',
    },
    'night': {
        'label': 'Ночь',
        'image': None,
        'gradient': 'linear-gradient(160deg, #050508 0%, #121826 50%, #1a1a2e 100%)',
    },
}

STYLE_PRESETS = {
    'classic': {
        'label': 'Классика',
        'theme': 'dark',
        'accent': 'blue',
        'background': 'default',
    },
    'ocean': {
        'label': 'Океан',
        'theme': 'dark',
        'accent': 'teal',
        'background': 'ocean',
    },
    'forest': {
        'label': 'Лес',
        'theme': 'dark',
        'accent': 'green',
        'background': 'forest',
    },
    'sunset': {
        'label': 'Закат',
        'theme': 'dark',
        'accent': 'orange',
        'background': 'sunset',
    },
    'light_day': {
        'label': 'Светлый день',
        'theme': 'light',
        'accent': 'blue',
        'background': 'minimal',
    },
    'cherry': {
        'label': 'Вишня',
        'theme': 'light',
        'accent': 'red',
        'background': 'default',
    },
}

HEX_RE = re.compile(r'^#[0-9a-fA-F]{6}$')


def normalize_hex(value, default='#2267e7'):
    if not value:
        return default
    value = value.strip().lower()
    if not value.startswith('#'):
        value = '#' + value
    if HEX_RE.match(value):
        return value
    return default


def darken_hex(hex_color, factor=0.82):
    hex_color = normalize_hex(hex_color)
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    return f'#{int(r * factor):02x}{int(g * factor):02x}{int(b * factor):02x}'


def hex_to_rgba(hex_color, alpha):
    hex_color = normalize_hex(hex_color)
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    return f'rgba({r}, {g}, {b}, {alpha})'


def accent_css_vars(accent_color, theme='dark'):
    accent = normalize_hex(accent_color)
    soft_alpha = 0.12 if theme == 'light' else 0.28
    return {
        'accent': accent,
        'accent_hover': darken_hex(accent),
        'accent_soft': hex_to_rgba(accent, soft_alpha),
        'link': accent,
        'link_soft': accent if theme == 'light' else hex_to_rgba(accent, 0.75),
    }


def validate_background(bg_id):
    if bg_id == 'custom':
        return 'custom'
    if bg_id in BACKGROUND_PRESETS:
        return bg_id
    return 'default'


def custom_bg_path(base_dir, user_id, ext='jpg'):
    return os.path.join(base_dir, 'static', 'uploads', 'backgrounds', f'{user_id}.{ext}')


def find_custom_background(base_dir, user_id):
    folder = os.path.join(base_dir, 'static', 'uploads', 'backgrounds')
    if not os.path.isdir(folder):
        return None
    for ext in ('jpg', 'jpeg', 'png', 'webp'):
        path = os.path.join(folder, f'{user_id}.{ext}')
        if os.path.isfile(path):
            return f'uploads/backgrounds/{user_id}.{ext}'
    return None


def find_custom_avatar(base_dir, user_id):
    folder = os.path.join(base_dir, 'static', 'uploads', 'avatars')
    if not os.path.isdir(folder):
        return None
    for ext in ('jpg', 'jpeg', 'png', 'webp'):
        path = os.path.join(folder, f'{user_id}.{ext}')
        if os.path.isfile(path):
            return f'uploads/avatars/{user_id}.{ext}'
    return None


def remove_custom_avatar(base_dir, user_id):
    folder = os.path.join(base_dir, 'static', 'uploads', 'avatars')
    if not os.path.isdir(folder):
        return
    for ext in ('jpg', 'jpeg', 'png', 'webp'):
        path = os.path.join(folder, f'{user_id}.{ext}')
        if os.path.isfile(path):
            os.remove(path)


def resolve_background_style(bg_id, base_dir, user_id=None, static_url_fn=None):
    """Returns dict: image_url, gradient, bg_class."""
    bg_id = validate_background(bg_id)
    result = {'image_url': None, 'gradient': None, 'bg_id': bg_id}

    if bg_id == 'custom' and user_id:
        rel = find_custom_background(base_dir, user_id)
        if rel and static_url_fn:
            result['image_url'] = static_url_fn('static', filename=rel)
        return result

    preset = BACKGROUND_PRESETS.get(bg_id, BACKGROUND_PRESETS['default'])
    if preset.get('image') and static_url_fn:
        result['image_url'] = static_url_fn('static', filename=preset['image'])
    result['gradient'] = preset.get('gradient')
    return result
