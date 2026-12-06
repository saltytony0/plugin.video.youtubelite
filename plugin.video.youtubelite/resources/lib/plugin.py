# -*- coding: utf-8 -*-
"""Routing: what each plugin:// URL shows or plays."""

import re
import urllib.parse

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

from . import extract
from .innertube import InnerTube, InnerTubeError, user_agent
from .kodi import (ADDON, label, log, max_height, notify, player_clients,
                   language, region)

BASE_URL = ''
# Channel pages only return the Videos tab when asked with this parameter.
VIDEOS_TAB = 'EgZ2aWRlb3PyBgQKAjoA'


# -- entry point ----------------------------------------------------------

def run(argv):
    global BASE_URL
    BASE_URL = argv[0]
    handle = int(argv[1])
    params = dict(urllib.parse.parse_qsl(argv[2][1:]))
    action = params.get('action') or 'root'

    if action == 'play':
        _play(handle, params)
        return

    try:
        if action == 'trending':
            _trending(handle)
        elif action == 'search':
            _search(handle)
        elif action == 'open':
            _open(handle)
        elif action == 'channel':
            _channel(handle, params.get('channel_id') or '')
        elif action == 'playlist':
            _playlist(handle, params.get('playlist_id') or '')
        elif action == 'more':
            _more(handle, params)
        elif action == 'settings':
            ADDON.openSettings()
            xbmc.executebuiltin('Container.Refresh')
            xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)
        else:
            _root(handle)
    except InnerTubeError as exc:
        log('request failed: %s' % exc, xbmc.LOGERROR)
        notify(str(exc))
        xbmcplugin.endOfDirectory(handle, succeeded=False, cacheToDisc=False)
    except Exception as exc:  # keep Kodi from spinning forever
        log('unexpected error: %s' % exc, xbmc.LOGERROR)
        notify('Unexpected error: %s' % exc)
        xbmcplugin.endOfDirectory(handle, succeeded=False, cacheToDisc=False)


def _client():
    return InnerTube(language=language(), region=region(),
                     player_clients=player_clients())


def url_for(**params):
    return BASE_URL + '?' + urllib.parse.urlencode(params)


# -- pages ----------------------------------------------------------------

def _root(handle):
    _add_folder(handle, label(30000, 'Trending'), url_for(action='trending'))
    _add_folder(handle, label(30001, 'Search'), url_for(action='search'))
    _add_folder(handle, label(30002, 'Open channel, playlist or video'),
                url_for(action='open'))
    _add_folder(handle, label(30003, 'Settings'), url_for(action='settings'))
    xbmcplugin.setContent(handle, 'files')
    xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)


def _trending(handle):
    client = _client()
    response = client.browse('FEtrending')
    items, _ = extract.collect(response)
    if not items:
        # The tabbed feed: same page, asked for with its params.
        response = client.browse('FEtrending', params='CgIIQhgB')
    _list(handle, response, 'browse')


def _search(handle):
    query = xbmcgui.Dialog().input(label(30001, 'Search'),
                                   type=xbmcgui.INPUT_ALPHANUM)
    query = query.strip()
    if not query:
        xbmcplugin.endOfDirectory(handle, succeeded=False, cacheToDisc=False)
        return
    _list(handle, _client().search(query), 'search')


def _open(handle):
    text = xbmcgui.Dialog().input(label(30004, 'Video, playlist or channel URL or ID'),
                                  type=xbmcgui.INPUT_ALPHANUM)
    text = text.strip()
    if not text:
        xbmcplugin.endOfDirectory(handle, succeeded=False, cacheToDisc=False)
        return
    kind, value = parse_target(text)
    if kind == 'channel':
        _channel(handle, value)
    elif kind == 'playlist':
        _playlist(handle, value)
    elif kind == 'video':
        _single_video(handle, value)
    else:
        _list(handle, _client().search(value), 'search')


def _channel(handle, channel_id):
    if not channel_id:
        _root(handle)
        return
    client = _client()
    response = client.browse(channel_id, params=VIDEOS_TAB)
    items, _ = extract.collect(response)
    if not items:
        # Some channels have no Videos tab we can ask for; show their home tab.
        response = client.browse(channel_id)
    _list(handle, response, 'browse')


def _playlist(handle, playlist_id):
    if not playlist_id:
        _root(handle)
        return
    browse_id = playlist_id if playlist_id.startswith('VL') else 'VL' + playlist_id
    _list(handle, _client().browse(browse_id), 'browse')


def _more(handle, params):
    token = params.get('token') or ''
    endpoint = params.get('endpoint') or 'browse'
    if not token:
        _root(handle)
        return
    _list(handle, _client().continuation(endpoint, token), endpoint)


def _single_video(handle, video_id):
    title = video_id
    try:
        response = _client().player(video_id)
        details = response.get('videoDetails') or {}
        title = details.get('title') or title
    except InnerTubeError as exc:
        log('could not describe %s: %s' % (video_id, exc))
    li = xbmcgui.ListItem(label=title)
    li.setInfo('video', {'title': title, 'mediatype': 'video'})
    li.setProperty('IsPlayable', 'true')
    xbmcplugin.addDirectoryItem(handle, url_for(action='play', video_id=video_id),
                                li, isFolder=False)
    xbmcplugin.setContent(handle, 'videos')
    xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)


# -- listing --------------------------------------------------------------

def _list(handle, response, endpoint):
    items, token = extract.collect(response)
    for item in items:
        _add_item(handle, item)
    if token:
        _add_folder(handle, '[B]%s[/B]' % label(30005, 'Next page'),
                    url_for(action='more', endpoint=endpoint, token=token))
    if not items and not token:
        notify(label(30006, 'Nothing found'))
    xbmcplugin.setContent(handle, 'videos')
    xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)


def _add_item(handle, item):
    kind = item.get('kind')
    title = item.get('title') or ''
    li = xbmcgui.ListItem(label=title)
    thumb = item.get('thumb')
    if thumb:
        li.setArt({'thumb': thumb, 'icon': thumb, 'poster': thumb})

    if kind == 'video':
        info = {'title': title, 'plot': item.get('description') or '',
                'mediatype': 'video'}
        if item.get('duration'):
            info['duration'] = item['duration']
        li.setInfo('video', info)
        if item.get('channel'):
            li.setProperty('label2', item['channel'])
        li.setProperty('IsPlayable', 'true')
        xbmcplugin.addDirectoryItem(handle,
                                    url_for(action='play', video_id=item['id']),
                                    li, isFolder=False)
    elif kind == 'channel':
        li.setInfo('video', {'title': title,
                             'plot': item.get('description') or '',
                             'mediatype': 'video'})
        xbmcplugin.addDirectoryItem(handle,
                                    url_for(action='channel', channel_id=item['id']),
                                    li, isFolder=True)
    elif kind == 'playlist':
        li.setInfo('video', {'title': title,
                             'plot': item.get('description') or '',
                             'mediatype': 'video'})
        xbmcplugin.addDirectoryItem(handle,
                                    url_for(action='playlist', playlist_id=item['id']),
                                    li, isFolder=True)


def _add_folder(handle, title, url):
    li = xbmcgui.ListItem(label=title)
    li.setInfo('video', {'title': title, 'mediatype': 'video'})
    xbmcplugin.addDirectoryItem(handle, url, li, isFolder=True)


# -- playback -------------------------------------------------------------

def _play(handle, params):
    """Resolve one video. Whatever happens, Kodi must be answered."""
    video_id = params.get('video_id') or ''
    try:
        if not video_id:
            _play_failed(handle, 'No video given')
            return
        _resolve(handle, video_id)
    except InnerTubeError as exc:
        log('playback of %s failed: %s' % (video_id, exc), xbmc.LOGERROR)
        _play_failed(handle, str(exc))
    except Exception as exc:
        log('unexpected playback error for %s: %s' % (video_id, exc), xbmc.LOGERROR)
        _play_failed(handle, str(exc))


def _resolve(handle, video_id):
    response = _client().player(video_id)
    details = response.get('videoDetails') or {}
    streams = response.get('streamingData') or {}
    title = details.get('title') or video_id

    li = xbmcgui.ListItem(label=title)
    li.setInfo('video', {
        'title': title,
        'plot': (details.get('shortDescription') or '')[:1500],
        'mediatype': 'video',
        'duration': int(details.get('lengthSeconds') or 0),
    })
    thumbnails = (details.get('thumbnail') or {}).get('thumbnails') or []
    if thumbnails:
        li.setArt({'thumb': thumbnails[-1].get('url', ''),
                   'icon': thumbnails[-1].get('url', '')})

    adaptive = _has_inputstream()
    agent = user_agent(response.get('_client') or 'ios')
    dash = streams.get('dashManifestUrl') if adaptive else None
    if dash:
        _resolve_adaptive(handle, li, dash, 'mpd', 'application/dash+xml', agent)
        return

    hls = streams.get('hlsManifestUrl') if adaptive else None
    if hls:
        _resolve_adaptive(handle, li, hls, 'hls', 'application/vnd.apple.mpegurl', agent)
        return

    fmt = _progressive(streams, max_height())
    if fmt:
        # Kodi takes HTTP headers after the path, past a "|".
        li.setPath('%s|User-Agent=%s' % (fmt['url'], agent))
        if fmt.get('mimeType'):
            li.setMimeType(fmt['mimeType'])
        li.setProperty('IsPlayable', 'true')
        li.setContentLookup(False)
        xbmcplugin.setResolvedUrl(handle, True, li)
        return

    _play_failed(handle, label(30007, 'No playable stream for this video'))


def _resolve_adaptive(handle, li, url, manifest_type, mime_type, agent):
    headers = 'User-Agent=%s' % agent
    li.setPath(url)
    li.setProperty('IsPlayable', 'true')
    li.setProperty('inputstream', 'inputstream.adaptive')
    li.setProperty('inputstream.adaptive.manifest_type', manifest_type)
    li.setProperty('inputstream.adaptive.manifest_headers', headers)
    li.setProperty('inputstream.adaptive.stream_headers', headers)
    li.setMimeType(mime_type)
    li.setContentLookup(False)
    xbmcplugin.setResolvedUrl(handle, True, li)


def _has_inputstream():
    """DASH and HLS need inputstream.adaptive; Kodi may lack it."""
    try:
        xbmcaddon.Addon('inputstream.adaptive')
        return True
    except Exception:
        log('inputstream.adaptive is not installed; falling back to MP4')
        return False


def _progressive(streams, limit):
    """Best single-file MP4 within the quality limit, if there is one."""
    best = None
    for fmt in streams.get('formats') or []:
        url = fmt.get('url')
        mime = fmt.get('mimeType') or ''
        if not url or not mime.startswith('video/mp4'):
            continue
        height = int(fmt.get('height') or 0)
        if limit and height and height > limit:
            continue
        if best is None or height > int(best.get('height') or 0):
            best = fmt
    return best


def _play_failed(handle, message):
    notify(message)
    xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())


# -- input parsing --------------------------------------------------------

def parse_target(text):
    """Work out what a URL or ID points at: ('video'|'channel'|'playlist'|'search', value)."""
    match = re.search(r'(?:v=|youtu\.be/|/embed/|/shorts/|/live/)([A-Za-z0-9_-]{11})', text)
    if match:
        return 'video', match.group(1)

    match = re.search(r'/channel/(UC[\w-]{22})', text)
    if match:
        return 'channel', match.group(1)

    match = re.search(r'[?&]list=([\w-]+)', text)
    if match:
        return 'playlist', match.group(1)

    if re.fullmatch(r'[A-Za-z0-9_-]{11}', text):
        return 'video', text
    if re.fullmatch(r'UC[\w-]{22}', text):
        return 'channel', text
    if re.fullmatch(r'(?:PL|UU|LL|FL|RD|OLAK5uy_)[\w-]{6,}', text):
        return 'playlist', text

    # A channel handle or anything else is worth a search.
    return 'search', text
