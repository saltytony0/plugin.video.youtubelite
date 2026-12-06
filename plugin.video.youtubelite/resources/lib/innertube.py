# -*- coding: utf-8 -*-
"""Minimal InnerTube client (the JSON API the YouTube clients use).

No API key and no sign-in are involved: requests are the same ones the
YouTube web and iOS apps send, so they only need urllib from the
standard library, which every Kodi install has.
"""

import json
import urllib.error
import urllib.request

from .kodi import log

WEB_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36')

PROFILES = {
    'web': {
        'client': {
            'clientName': 'WEB',
            'clientVersion': '2.20240726.00.00',
        },
        'headers': {
            'User-Agent': WEB_UA,
            'X-YouTube-Client-Name': '1',
            'X-YouTube-Client-Version': '2.20240726.00.00',
            'Origin': 'https://www.youtube.com',
            'Referer': 'https://www.youtube.com/',
        },
    },
    'ios': {
        'client': {
            'clientName': 'IOS',
            'clientVersion': '19.45.4',
            'deviceMake': 'Apple',
            'deviceModel': 'iPhone16,2',
            'osName': 'iPhone',
            'osVersion': '18.1.0.22B83',
        },
        'headers': {
            'User-Agent': ('com.google.ios.youtube/19.45.4 '
                           '(iPhone16,2; U; CPU iOS 18_1_0 like Mac OS X;)'),
            'X-YouTube-Client-Name': '5',
            'X-YouTube-Client-Version': '19.45.4',
            'Origin': 'https://www.youtube.com',
        },
    },
    'android_vr': {
        'client': {
            'clientName': 'ANDROID_VR',
            'clientVersion': '1.60.19',
            'deviceMake': 'Oculus',
            'deviceModel': 'Quest 3',
            'osName': 'Android',
            'osVersion': '12',
            'androidSdkVersion': 32,
        },
        'headers': {
            'User-Agent': ('com.google.android.apps.youtube.vr.oculus/1.60.19 '
                           '(Linux; U; Android 12; GB) gzip'),
            'X-YouTube-Client-Name': '28',
            'X-YouTube-Client-Version': '1.60.19',
            'Origin': 'https://www.youtube.com',
        },
    },
}

ENDPOINT = 'https://www.youtube.com/youtubei/v1/%s?prettyPrint=false'


class InnerTubeError(Exception):
    """A request failed, or YouTube gave nothing usable back."""


def user_agent(name):
    """The User-Agent of the client that produced a stream URL."""
    profile = PROFILES.get(name) or PROFILES['ios']
    return profile['headers'].get('User-Agent', WEB_UA)


class InnerTube(object):
    def __init__(self, language='en', region='US',
                 player_clients=('ios', 'android_vr', 'web')):
        self.language = language or 'en'
        self.region = (region or 'US').upper()
        self.player_clients = player_clients or ('ios', 'android_vr', 'web')

    # -- plumbing ---------------------------------------------------------

    def _context(self, profile):
        client = dict(profile['client'])
        client['hl'] = self.language
        client['gl'] = self.region
        return {
            'client': client,
            'user': {'lockedSafetyMode': False},
            'request': {'useSsl': True, 'internalExperimentFlags': []},
        }

    def _post(self, endpoint, payload):
        profile = payload.pop('_profile', PROFILES['web'])
        data = dict(payload)
        data['context'] = self._context(profile)
        body = json.dumps(data, separators=(',', ':')).encode('utf-8')
        request = urllib.request.Request(ENDPOINT % endpoint, data=body,
                                         method='POST')
        request.add_header('Content-Type', 'application/json')
        request.add_header('Accept', 'application/json')
        for name, value in profile.get('headers', {}).items():
            request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read().decode('utf-8')
        except urllib.error.HTTPError as exc:
            raise InnerTubeError('HTTP %s from YouTube' % exc.code) from exc
        except Exception as exc:
            raise InnerTubeError('Cannot reach YouTube: %s' % exc) from exc
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise InnerTubeError('YouTube sent an unreadable answer') from exc

    # -- browsing ---------------------------------------------------------

    def search(self, query='', token=None):
        payload = {'query': query} if not token else {'continuation': token}
        return self._post('search', payload)

    def browse(self, browse_id, params=None, token=None):
        payload = {'browseId': browse_id}
        if params:
            payload['params'] = params
        if token:
            payload = {'continuation': token}
        return self._post('browse', payload)

    def continuation(self, endpoint, token):
        return self._post(endpoint, {'continuation': token})

    # -- playback ---------------------------------------------------------

    def player(self, video_id):
        """Ask each client in turn for a playable stream."""
        problems = []
        for name in self.player_clients:
            profile = PROFILES.get(name) or PROFILES['ios']
            payload = {
                '_profile': profile,
                'videoId': video_id,
                'contentCheckOk': True,
                'racyCheckOk': True,
            }
            try:
                response = self._post('player', payload)
            except InnerTubeError as exc:
                problems.append('%s: %s' % (name, exc))
                continue
            status = response.get('playabilityStatus') or {}
            streams = response.get('streamingData') or {}
            playable = (streams.get('dashManifestUrl') or streams.get('hlsManifestUrl')
                        or streams.get('formats') or streams.get('adaptiveFormats'))
            if status.get('status') == 'OK' and playable:
                log('stream resolved by %s client' % name)
                # Lets the caller send the same User-Agent with the stream.
                response['_client'] = name
                return response
            problems.append('%s: %s' % (name, status.get('reason') or status.get('status')
                                        or 'no streams'))
        raise InnerTubeError('; '.join(problems) or 'no playable stream')
