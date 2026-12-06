# -*- coding: utf-8 -*-
"""Small wrappers around the Kodi API, plus the add-on's settings."""

import xbmc
import xbmcaddon
import xbmcgui

ADDON = xbmcaddon.Addon()
ADDON_NAME = ADDON.getAddonInfo('name')
LOG_PREFIX = '[%s] ' % ADDON_NAME

# Index into this tuple is the value stored by the "quality" setting.
QUALITY_HEIGHTS = (480, 720, 1080, 1440, 2160, 0)


def log(message, level=xbmc.LOGINFO):
    xbmc.log(LOG_PREFIX + str(message), level)


def notify(message, heading=None):
    xbmcgui.Dialog().notification(heading or ADDON_NAME, str(message),
                                  xbmcgui.NOTIFICATION_INFO, 5000)


def label(string_id, fallback):
    """Localised string, with the English text as fallback."""
    try:
        text = ADDON.getLocalizedString(string_id)
    except Exception:
        text = ''
    return text or fallback


def setting(key, default=''):
    try:
        value = ADDON.getSetting(key)
    except Exception:
        return default
    return value if value not in (None, '') else default


def setting_int(key, default=0):
    try:
        return int(ADDON.getSetting(key))
    except (TypeError, ValueError):
        return default


def max_height():
    """Highest video height to pick, or 0 for no limit."""
    index = setting_int('quality', 2)
    if not 0 <= index < len(QUALITY_HEIGHTS):
        index = 2
    return QUALITY_HEIGHTS[index]


def language():
    return setting('language', 'en')


def region():
    return setting('region', 'US')


def player_clients():
    """Client profiles to try, in order, when asking for a stream."""
    index = setting_int('player_client', 0)
    if index == 1:
        return ('ios',)
    if index == 2:
        return ('web',)
    if index == 3:
        return ('android_vr',)
    return ('ios', 'android_vr', 'web')
