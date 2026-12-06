# -*- coding: utf-8 -*-
"""Pull folders, videos and the "next page" token out of InnerTube JSON.

The renderers YouTube uses change every so often, so rather than read one
exact path this walks the whole answer and picks up whatever renderers it
recognises, keeping the order they appear in.
"""

RENDERERS = {
    'videoRenderer': 'video',
    'gridVideoRenderer': 'video',
    'compactVideoRenderer': 'video',
    'playlistVideoRenderer': 'video',
    'reelItemRenderer': 'video',
    'channelRenderer': 'channel',
    'gridChannelRenderer': 'channel',
    'playlistRenderer': 'playlist',
    'gridPlaylistRenderer': 'playlist',
    'lockupViewModel': 'lockup',
}


def collect(data):
    """Return (items, next_token) for one API answer."""
    items = []
    tokens = []
    _walk(data, items, tokens, 0)
    unique = []
    seen = set()
    for item in items:
        if not item or not item.get('id'):
            continue
        key = (item['kind'], item['id'])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique, (tokens[0] if tokens else '')


def _walk(node, items, tokens, depth):
    if depth > 40:
        return
    if isinstance(node, dict):
        for key, value in node.items():
            kind = RENDERERS.get(key)
            if kind:
                item = _parse(kind, value)
                if item:
                    items.append(item)
            elif key == 'continuationCommand' and isinstance(value, dict):
                token = value.get('token')
                if token:
                    tokens.append(token)
            elif key == 'nextContinuationData' and isinstance(value, dict):
                token = value.get('continuation')
                if token:
                    tokens.append(token)
            _walk(value, items, tokens, depth + 1)
    elif isinstance(node, list):
        for child in node:
            _walk(child, items, tokens, depth + 1)


def _parse(kind, value):
    if not isinstance(value, dict):
        return None
    if kind == 'video':
        return _video(value)
    if kind == 'channel':
        return _channel(value)
    if kind == 'playlist':
        return _playlist(value)
    if kind == 'lockup':
        return _lockup(value)
    return None


# -- renderer parsers -----------------------------------------------------

def _video(value):
    video_id = value.get('videoId')
    if not video_id:
        return None
    return {
        'kind': 'video',
        'id': video_id,
        # reelItemRenderer (short shelves) calls its title "headline".
        'title': (_text(value.get('title')) or _text(value.get('headline'))
                  or 'Video %s' % video_id),
        'thumb': _thumbnail(value),
        'duration': _duration(value),
        'channel': (_text(value.get('ownerText'))
                    or _text(value.get('longBylineText'))
                    or _text(value.get('shortBylineText'))),
        'description': _snippet(value),
    }


def _channel(value):
    channel_id = value.get('channelId')
    if not channel_id:
        return None
    return {
        'kind': 'channel',
        'id': channel_id,
        'title': _text(value.get('title')) or channel_id,
        'thumb': _thumbnail(value),
        'description': (_snippet(value)
                        or _text(value.get('videoCountText'))
                        or _text(value.get('subscriberCountText'))),
    }


def _playlist(value):
    playlist_id = value.get('playlistId')
    if not playlist_id or playlist_id.startswith('RD'):
        # "RD" lists are auto-generated mixes, which cannot be browsed.
        return None
    return {
        'kind': 'playlist',
        'id': playlist_id,
        'title': _text(value.get('title')) or playlist_id,
        'thumb': _thumbnail(value),
        'description': (_text(value.get('videoCountText'))
                        or _text(value.get('videoCountShortText'))
                        or _snippet(value)),
    }


def _lockup(value):
    """The newer unified renderer, used for mixes and playlists."""
    content_id = value.get('contentId') or ''
    if not content_id or content_id.startswith('RD'):
        return None
    content_type = str(value.get('contentType') or '').upper()
    metadata = value.get('metadata') or {}
    meta = metadata.get('lockupMetadataViewModel') or {}
    title = _text(meta.get('title')) or _text(value.get('title')) or content_id
    thumb = _lockup_thumbnail(value)
    if 'PLAYLIST' in content_type or content_id.startswith(('PL', 'UU', 'LL', 'FL', 'OLAK')):
        return {'kind': 'playlist', 'id': content_id, 'title': title,
                'thumb': thumb, 'description': ''}
    if 'CHANNEL' in content_type or (content_id.startswith('UC') and len(content_id) == 24):
        return {'kind': 'channel', 'id': content_id, 'title': title,
                'thumb': thumb, 'description': ''}
    if len(content_id) == 11:
        return {'kind': 'video', 'id': content_id, 'title': title,
                'thumb': thumb, 'duration': 0, 'channel': '', 'description': ''}
    return None


# -- small helpers --------------------------------------------------------

def _text(value):
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ''
    simple = value.get('simpleText')
    if isinstance(simple, str):
        return simple
    runs = value.get('runs')
    if isinstance(runs, list):
        return ''.join(str(run.get('text', '')) for run in runs
                       if isinstance(run, dict))
    return ''


def _thumbnail(value):
    thumbs = value.get('thumbnail') or value.get('thumbnails') or []
    if isinstance(thumbs, dict):
        thumbs = thumbs.get('thumbnails') or []
    url = ''
    if isinstance(thumbs, list):
        for thumb in thumbs:
            if isinstance(thumb, dict) and thumb.get('url'):
                url = thumb['url']
    return url


def _lockup_thumbnail(value):
    image = value.get('contentImage')
    if not isinstance(image, dict):
        return _first_url(value)
    view_model = image.get('thumbnailViewModel')
    if not isinstance(view_model, dict):
        return _first_url(value)
    image_node = view_model.get('image')
    sources = image_node.get('sources') if isinstance(image_node, dict) else None
    for source in sources or []:
        if isinstance(source, dict) and source.get('url'):
            return source['url']
    return _first_url(value)


def _first_url(node, depth=0):
    if depth > 12:
        return ''
    if isinstance(node, dict):
        for key, value in node.items():
            if key == 'url' and isinstance(value, str) and value.startswith('http'):
                return value
            found = _first_url(value, depth + 1)
            if found:
                return found
    elif isinstance(node, list):
        for child in node:
            found = _first_url(child, depth + 1)
            if found:
                return found
    return ''


def _snippet(value):
    text = _text(value.get('descriptionSnippet'))
    if text:
        return text
    for snippet in value.get('detailedMetadataSnippets') or []:
        if isinstance(snippet, dict):
            text = _text(snippet.get('snippetText'))
            if text:
                return text
    return ''


def _duration(value):
    text = _text(value.get('lengthText'))
    if not text:
        for overlay in value.get('thumbnailOverlays') or []:
            if not isinstance(overlay, dict):
                continue
            status = overlay.get('thumbnailOverlayTimeStatusRenderer') or {}
            text = _text(status.get('text'))
            if text:
                break
    return parse_duration(text)


def parse_duration(text):
    """'12:34' or '1:02:03' to seconds; 0 for 'LIVE' or anything odd."""
    if not text or ':' not in text:
        return 0
    try:
        parts = [int(part) for part in text.split(':')]
    except ValueError:
        return 0
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds
