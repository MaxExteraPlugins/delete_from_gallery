# -*- coding: utf-8 -*-
__id__ = "delete_from_gallery"
__name__ = "Delete From Gallery"
__description__ = (
    "Adds 'Delete from device' and 'Send and delete' buttons to the attachment picker menu.\n\n"
    "Добавляет кнопки «Удалить с устройства» и «Отправить и удалить» в меню выбора медиа."
)
__author__ = "@itNotMax - @MaxExteraPlugins"
__version__ = "1.2.8"
__icon__ = "MaxExteraPluginsStickers/23"
__min_version__ = "12.10.6"
__app_version__ = ">=12.10.6"
__sdk_version__ = ">=1.4.3.3"

from typing import Any, List
import json
import time
import threading
import urllib.request

from base_plugin import BasePlugin, MethodHook
from android_utils import run_on_ui_thread, OnClickListener
from client_utils import get_last_fragment
from hook_utils import get_private_field
from ui.settings import Header, Text, Divider
from ui.alert import AlertDialogBuilder
from ui.bulletin import BulletinHelper


DELETE_ITEM_ID = 101
SEND_AND_DELETE_ITEM_ID = 102



class L:
    _T = {
        "delete_from_device": {
            "ru": "Удалить с устройства",
            "en": "Delete from device",
        },
        "send_and_delete": {
            "ru": "Отправить и удалить",
            "en": "Send and delete",
        },
        "no_media_selected": {
            "ru": "Медиа не выбраны",
            "en": "No media selected",
        },
        "no_valid_media": {
            "ru": "Нет подходящих медиа для удаления",
            "en": "No valid media to delete",
        },
        "confirm_delete": {
            "ru": "Подтвердите удаление в системном диалоге",
            "en": "Confirm deletion in system dialog",
        },
        "cannot_get_activity": {
            "ru": "Не удалось получить контекст активности",
            "en": "Cannot get activity context",
        },
        "failed_request_delete": {
            "ru": "Не удалось запросить удаление",
            "en": "Failed to request deletion",
        },
        "deleted_count": {
            "ru": "Удалено файлов: {0}",
            "en": "Deleted {0} file(s)",
        },
        "cannot_delete_files": {
            "ru": "Не удалось удалить файлы",
            "en": "Could not delete files",
        },
        "failed_send_media": {
            "ru": "Не удалось отправить медиа",
            "en": "Failed to send media",
        },
        "settings_channel": {
            "ru": "Канал автора",
            "en": "Author's Channel",
        },
        "settings_donate": {
            "ru": "Поддержать автора",
            "en": "Support author",
        },
        "settings_donate_sub": {
            "ru": "Донат на развитие и поддержку плагинов",
            "en": "Donate to support development",
        },
        "settings_bug_report": {
            "ru": "Сообщить о баге",
            "en": "Report a bug",
        },
        "settings_bug_report_sub": {
            "ru": "Написать о проблеме или предложении",
            "en": "Report an issue or suggestion",
        },
        "install_card_title": {
            "ru": "Спасибо за установку!",
            "en": "Thank you for installing!",
        },
        "install_card_msg": {
            "ru": (
                "Надеемся, что плагин будет вам полезен!\n\n"
                "Мы делаем плагины бесплатными и доступными для всех: пожалуйста, поддержите нас подпиской. "
                "Там будут только важные новости, обновления и розыгрыши."
            ),
            "en": (
                "We hope this plugin will be useful to you!\n\n"
                "We keep our plugins free and open for everyone: please support us with a subscription. "
                "We only post key news, updates, and giveaways."
            ),
        },
        "subscribe_btn": {
            "ru": "Подписаться",
            "en": "Subscribe",
        },
        "remind_later_btn": {
            "ru": "Напомнить позже",
            "en": "Remind later",
        },

        "sub_thank_you": {
            "ru": "Спасибо за подписку на наш канал!",
            "en": "Thank you for subscribing to our channel!",
        },
        "sub_thank_you_after_expired": {
            "ru": "Спасибо за подписку на наш канал!\nПлагин продолжит работу!",
            "en": "Thank you for subscribing to our channel!\nThe plugin will continue working!",
        },
        "sub_not_found": {
            "ru": "Подписка не обнаружена. Пожалуйста, подпишитесь на канал.",
            "en": "Subscription not found. Please subscribe to the channel.",
        },
    }

    @classmethod
    def is_ru(cls) -> bool:
        try:
            from org.telegram.messenger import LocaleController
            cur = str(LocaleController.getInstance().getCurrentLocale().getLanguage() or "").lower()
            if cur.startswith("ru") or cur.startswith("uk") or cur.startswith("be"):
                return True
            if cur:
                return False
        except Exception:
            pass

        try:
            from java.util import Locale
            code = str(Locale.getDefault().getLanguage() or "").lower()
            if code.startswith("ru") or code.startswith("uk") or code.startswith("be"):
                return True
        except Exception:
            pass

        return False

    @classmethod
    def g(cls, key: str, *args) -> str:
        lang = "ru" if cls.is_ru() else "en"
        entry = cls._T.get(key)
        if not entry:
            return key
        val = entry.get(lang, entry.get("en", key))
        if args:
            try:
                return val.format(*args)
            except Exception:
                return val
        return val



# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================
class AuthorChannelHelper:
    CONFIG_URL = "https://raw.githubusercontent.com/MaxExteraPlugins/config/main/links.json"
    GLOBAL_PREFS_NAME = "max_extera_plugins_global"
    HINT_TAG = "mep_sub_hint_cell"

    DEFAULT_LINKS = {
        "channel_username": "MaxExteraPlugins",
        "channel_url": "https://t.me/MaxExteraPlugins",
        "header": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "buttons": [
            {"title": {"ru": "Канал автора", "en": "Author's Channel"}, "icon": "msg_channel", "url": "https://t.me/MaxExteraPlugins"},
            {"title": {"ru": "Сообщить о баге", "en": "Report a bug"}, "icon": "msg_help", "url": "https://t.me/MaxExteraBot"}
        ]
    }

    _TEXTS = {
        "hint_title": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "hint_subtitle": {
            "ru": "Вы используете наши плагины — будем рады подписке!",
            "en": "You use our plugins — we'd appreciate your subscription!"
        },
        "settings_channel": {"ru": "Канал автора", "en": "Author's Channel"},
        "settings_bug_report": {"ru": "Сообщить о баге", "en": "Report a bug"}
    }

    @classmethod
    def is_ru(cls) -> bool:
        try:
            from org.telegram.messenger import LocaleController
            lang = str(LocaleController.getInstance().getCurrentLocale().getLanguage() or "").lower()
            return lang in ("ru", "be", "uk", "kk")
        except Exception:
            return True

    @classmethod
    def tr(cls, key: str) -> str:
        entry = cls._TEXTS.get(key, {})
        return entry.get("ru" if cls.is_ru() else "en", entry.get("en", key))

    def __init__(self, plugin, icon_sticker=None):
        self.plugin = plugin
        self.icon_sticker = icon_sticker or getattr(plugin, "__icon__", "MaxExteraPluginsStickers/1")
        self._stopped = False
        self._not_sub_verified = False
        self._recheck_on_resume = False
        self._dialogs_hooks = []

    def _get_global_prefs(self):
        try:
            from org.telegram.messenger import ApplicationLoader
            ctx = ApplicationLoader.applicationContext
            if ctx is not None:
                return ctx.getSharedPreferences(self.GLOBAL_PREFS_NAME, 0)
        except Exception:
            pass
        return None

    def _get_g_bool(self, key: str, default: bool = False) -> bool:
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                return bool(prefs.getBoolean(key, default))
        except Exception:
            pass
        return default

    def _set_g_bool(self, key: str, val: bool):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                prefs.edit().putBoolean(key, bool(val)).apply()
        except Exception:
            pass

    def _get_g_long(self, key: str, default: int = 0) -> int:
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                return int(prefs.getLong(key, int(default)))
        except Exception:
            pass
        return int(default)

    def _set_g_long(self, key: str, val: int):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                prefs.edit().putLong(key, int(val)).apply()
        except Exception:
            pass

    def _get_g_str(self, key: str, default=None):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                return prefs.getString(key, default)
        except Exception:
            pass
        return default

    def _set_g_str(self, key: str, val: str):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                prefs.edit().putString(key, str(val)).apply()
        except Exception:
            pass

    def _is_globally_dismissed(self) -> bool:
        if self._get_g_bool("sub_card_dismissed", False):
            return True
        try:
            if bool(self.plugin.get_setting("never_show_sub_prompt", False)):
                self._set_g_bool("sub_card_dismissed", True)
                return True
        except Exception:
            pass
        return False

    def _is_globally_subscribed(self) -> bool:
        if self._get_g_bool("sub_was_subscribed", False):
            return True
        try:
            if bool(self.plugin.get_setting("was_subscribed", False)):
                self._set_g_bool("sub_was_subscribed", True)
                return True
        except Exception:
            pass
        return False

    def on_load(self):
        self._stopped = False
        self._not_sub_verified = False
        self._recheck_on_resume = False
        self._load_remote_links_async()
        if not self._is_globally_dismissed() and not self._is_globally_subscribed():
            self._install_dialogs_hooks()
            self._check_initial_subscription_flow()

    def on_event(self, event_type):
        try:
            if self._stopped or not self._recheck_on_resume:
                return
            if self._is_globally_dismissed() or self._is_globally_subscribed():
                self._recheck_on_resume = False
                self._hide_hint_now()
                return
            name = str(event_type).upper()
            if name.endswith("START") or name.endswith("RESUME"):
                self._recheck_on_resume = False
                def _bg_check():
                    try:
                        if self._stopped:
                            return
                        if self.is_subscribed():
                            self._set_g_bool("sub_was_subscribed", True)
                            try:
                                self.plugin.set_setting("was_subscribed", True)
                            except Exception:
                                pass
                            self._not_sub_verified = False
                            self._hide_hint_now()
                    except Exception:
                        pass
                from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
                run_on_queue(_bg_check, EXTERNAL_NETWORK_QUEUE)
        except Exception:
            pass

    def on_unload(self):
        self._stopped = True
        self._unhook_dialogs()

    def is_allowed(self) -> bool:
        return True

    def _get_links(self) -> dict:
        import json
        raw = self._get_g_str("remote_links_cache", None)
        if not raw:
            raw = self.plugin.get_setting("remote_links_cache", None)
        if raw:
            try:
                data = json.loads(str(raw))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return self.DEFAULT_LINKS

    def _load_remote_links_async(self):
        def worker():
            try:
                if self._stopped:
                    return
                import time, urllib.request, json
                now = int(time.time())
                last_ts = self._get_g_long("remote_links_cache_ts", 0)
                if not last_ts:
                    last_ts = int(self.plugin.get_setting("remote_links_cache_ts", 0) or 0)
                cached = self._get_g_str("remote_links_cache", None) or self.plugin.get_setting("remote_links_cache", None)
                if now - last_ts < 21600 and cached:
                    cid = self._get_g_long("resolved_channel_id", 0) or int(self.plugin.get_setting("resolved_channel_id", 0) or 0)
                    if not cid:
                        links = self._get_links()
                        self._resolve_channel_in_telegram(links.get("channel_username", "MaxExteraPlugins"))
                    return
                req = urllib.request.Request(self.CONFIG_URL, headers={"User-Agent": "MaxExteraPlugins"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    if resp.status == 200 and not self._stopped:
                        data = json.loads(resp.read().decode("utf-8"))
                        if isinstance(data, dict):
                            raw_str = json.dumps(data)
                            self._set_g_str("remote_links_cache", raw_str)
                            self._set_g_long("remote_links_cache_ts", now)
                            try:
                                self.plugin.set_setting("remote_links_cache", raw_str)
                                self.plugin.set_setting("remote_links_cache_ts", now)
                            except Exception:
                                pass
                            self._resolve_channel_in_telegram(data.get("channel_username", "MaxExteraPlugins"))
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(worker, EXTERNAL_NETWORK_QUEUE)

    def _open_url(self, url: str, view=None):
        try:
            from org.telegram.messenger.browser import Browser
            from org.telegram.messenger import ApplicationLoader
            from client_utils import get_last_fragment
            ctx = None
            if view is not None:
                ctx = view.getContext()
            if ctx is None:
                frag = get_last_fragment()
                if frag is not None:
                    ctx = frag.getParentActivity()
            if ctx is None:
                ctx = ApplicationLoader.applicationContext
            Browser.openUrl(ctx, url)
        except Exception:
            pass

    def _resolve_channel_in_telegram(self, username: str):
        try:
            from org.telegram.messenger import UserConfig, MessagesController
            from org.telegram.tgnet import TLRPC, ConnectionsManager
            from client_utils import RequestCallback
            clean_user = str(username or "").lstrip("@")
            if not clean_user:
                return
            acc = int(UserConfig.selectedAccount)
            mc = MessagesController.getInstance(acc)
            if not mc:
                return
            req = TLRPC.TL_contacts_resolveUsername()
            req.username = clean_user
            helper_ref = self
            def _on_resolved(response, error):
                try:
                    if helper_ref._stopped or error is not None or response is None:
                        return
                    chats = getattr(response, "chats", None)
                    if chats is not None and chats.size() > 0:
                        try:
                            MessagesController.getInstance(acc).putChats(chats, False)
                        except Exception:
                            pass
                        c = chats.get(0)
                        cid = int(getattr(c, "id", 0) or 0)
                        if cid > 0:
                            helper_ref._set_g_long("resolved_channel_id", cid)
                            try:
                                helper_ref.plugin.set_setting("resolved_channel_id", cid)
                            except Exception:
                                pass
                except Exception:
                    pass
            ConnectionsManager.getInstance(acc).sendRequest(req, RequestCallback(_on_resolved, acc))
        except Exception:
            pass

    def is_subscribed(self) -> bool:
        try:
            from org.telegram.messenger import UserConfig, MessagesController, MessagesStorage
            from java.lang import Long as JLong
            links = self._get_links()
            target = str(links.get("channel_username", "MaxExteraPlugins") or "MaxExteraPlugins").lower().lstrip("@")
            saved_cid = self._get_g_long("resolved_channel_id", 0) or int(self.plugin.get_setting("resolved_channel_id", 0) or 0)

            for acc in range(UserConfig.MAX_ACCOUNT_COUNT):
                try:
                    uconf = UserConfig.getInstance(acc)
                    if not uconf.isClientActivated():
                        continue

                    mc = MessagesController.getInstance(acc)
                    storage = MessagesStorage.getInstance(acc)

                    # 1. In-memory check by resolved_channel_id
                    if saved_cid and mc is not None:
                        try:
                            c = mc.getChat(JLong(saved_cid))
                            if c is not None:
                                left = bool(getattr(c, "left", True))
                                kicked = bool(getattr(c, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 2. In-memory check by username
                    if mc is not None:
                        try:
                            chat = mc.getUserOrChat(target)
                            if chat is not None:
                                cid = int(getattr(chat, "id", 0) or 0)
                                if cid and not saved_cid:
                                    saved_cid = cid
                                    self._set_g_long("resolved_channel_id", cid)
                                    try:
                                        self.plugin.set_setting("resolved_channel_id", cid)
                                    except Exception:
                                        pass
                                left = bool(getattr(chat, "left", True))
                                kicked = bool(getattr(chat, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 3. In-memory dialogs check
                    if mc is not None:
                        try:
                            dialog_lists = []
                            d_chan = getattr(mc, "dialogsChannelsOnly", None)
                            if d_chan is not None and d_chan.size() > 0:
                                dialog_lists.append(d_chan)
                            d_all = mc.getAllDialogs() if hasattr(mc, "getAllDialogs") else getattr(mc, "allDialogs", None)
                            if d_all is not None and d_all.size() > 0:
                                dialog_lists.append(d_all)

                            for d_list in dialog_lists:
                                limit = min(d_list.size(), 300)
                                for i in range(limit):
                                    d = d_list.get(i)
                                    did = getattr(d, "id", 0)
                                    if did < 0:
                                        cid = -did
                                        if saved_cid and cid == saved_cid:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                left = bool(getattr(c, "left", True))
                                                kicked = bool(getattr(c, "kicked", False))
                                                if not left and not kicked:
                                                    return True
                                        else:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                uname = str(getattr(c, "username", "") or "").lower()
                                                if uname == target:
                                                    if not saved_cid:
                                                        saved_cid = cid
                                                        self._set_g_long("resolved_channel_id", cid)
                                                        try:
                                                            self.plugin.set_setting("resolved_channel_id", cid)
                                                        except Exception:
                                                            pass
                                                    left = bool(getattr(c, "left", True))
                                                    kicked = bool(getattr(c, "kicked", False))
                                                    if not left and not kicked:
                                                        return True
                        except Exception:
                            pass

                    # 4. Storage check (SQLite on disk)
                    if storage is not None and saved_cid:
                        try:
                            if storage.containsLocalDialog(JLong(-saved_cid)):
                                c_sync = storage.getChatSync(JLong(saved_cid))
                                if c_sync is not None:
                                    left = bool(getattr(c_sync, "left", True))
                                    kicked = bool(getattr(c_sync, "kicked", False))
                                    if not left and not kicked:
                                        return True
                                else:
                                    return True
                        except Exception:
                            pass

                        try:
                            db = storage.getDatabase()
                            if db is not None:
                                cur = db.queryFinalized("SELECT did FROM dialogs WHERE did = ?", [JLong(-saved_cid)])
                                if cur is not None:
                                    has_row = bool(cur.next())
                                    cur.dispose()
                                    if has_row:
                                        return True
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def _build_author_items(self):
        from ui.settings import Header, Text
        links = self._get_links()
        buttons_config = links.get("buttons")

        author_items = []
        if isinstance(buttons_config, list):
            for btn in buttons_config:
                if not isinstance(btn, dict):
                    continue
                raw_url = btn.get("url")
                if isinstance(raw_url, dict):
                    keys = [
                        getattr(self.plugin, "id", None),
                        globals().get("__id__", None),
                        globals().get("__name__", None),
                        self.plugin.__class__.__name__
                    ]
                    keys += [k.lower() for k in keys if isinstance(k, str)]
                    resolved_url = ""
                    for k in keys:
                        if k and k in raw_url:
                            resolved_url = str(raw_url[k] or "").strip()
                            if resolved_url:
                                break
                    url = resolved_url
                elif isinstance(raw_url, str):
                    url = raw_url.strip()
                else:
                    url = ""

                if not url:
                    continue

                title_data = btn.get("title")
                if isinstance(title_data, dict):
                    title = title_data.get("ru" if self.is_ru() else "en") or title_data.get("en") or title_data.get("ru") or ""
                elif isinstance(title_data, str) and title_data:
                    title = title_data
                else:
                    title = btn.get("title_ru" if self.is_ru() else "title_en") or btn.get("title_ru") or btn.get("title_en") or ""

                if not title:
                    continue
                icon = str(btn.get("icon") or "msg_channel").strip()

                def make_click(u):
                    return lambda v=None: self._open_url(u, v)

                author_items.append(Text(text=title, icon=icon, on_click=make_click(url)))
        else:
            for k, text_key, icon_name in [
                ("channel_url", "settings_channel", "msg_channel"),
                ("bug_report_url", "settings_bug_report", "msg_help")
            ]:
                u = str(links.get(k) or "").strip()
                if u:
                    author_items.append(Text(text=self.tr(text_key), icon=icon_name, on_click=lambda v=None, target_u=u: self._open_url(target_u, v)))

        hdr = links.get("header") or "MaxExteraPlugins"
        if isinstance(hdr, dict):
            hdr_text = hdr.get("ru" if self.is_ru() else "en") or hdr.get("ru") or hdr.get("en") or "MaxExteraPlugins"
        else:
            hdr_text = str(hdr)
        return hdr_text, author_items

    def append_settings(self, original_items=None) -> list:
        from ui.settings import Header, Divider

        if original_items and any(getattr(x, "text", "") == "MaxExteraPlugins" for x in original_items if type(x).__name__ == "Header"):
            return original_items

        hdr_text, author_items = self._build_author_items()
        res = list(original_items) if original_items else []
        if author_items:
            if res and type(res[-1]).__name__ != "Divider":
                res.append(Divider())
            res.append(Header(text=hdr_text))
            res.extend(author_items)
        return res

    def prepend_settings(self, original_items=None) -> list:
        return self.append_settings(original_items)

    def _is_main_dialogs_screen(self, fragment) -> bool:
        try:
            if fragment is None:
                return False
            if str(fragment.getClass().getName()) != "org.telegram.ui.DialogsActivity":
                return False
            from hook_utils import get_private_field
            try:
                fid = get_private_field(fragment, "folderId")
                if fid is not None and int(fid) != 0:
                    return False
            except Exception:
                pass
            try:
                only_sel = get_private_field(fragment, "onlySelect")
                if bool(only_sel):
                    return False
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _get_current_dialogs_fragment(self):
        try:
            from java import jclass
            LaunchActivity = jclass("org.telegram.ui.LaunchActivity")
            if hasattr(LaunchActivity, "getLastFragmentIncludeMainTabs"):
                f = LaunchActivity.getLastFragmentIncludeMainTabs()
                if f is not None and self._is_main_dialogs_screen(f):
                    return f
        except Exception:
            pass
        try:
            from client_utils import get_last_fragment
            f = get_last_fragment()
            if f is not None and self._is_main_dialogs_screen(f):
                return f
        except Exception:
            pass
        return None

    def _install_dialogs_hooks(self):
        if self._dialogs_hooks:
            return
        try:
            from hook_utils import find_class
            from base_plugin import MethodHook
            hook_all = getattr(self.plugin, "hook_all_methods", None)
            if hook_all is None:
                return
            dialogs_clazz = find_class("org.telegram.ui.DialogsActivity")
            if dialogs_clazz is None:
                return
            helper_ref = self

            class _MepDialogsHook(MethodHook):
                def after_hooked_method(self, param):
                    try:
                        if helper_ref._stopped or not helper_ref._not_sub_verified:
                            return
                        if helper_ref._is_globally_dismissed() or helper_ref._is_globally_subscribed():
                            helper_ref._hide_hint_on_fragment(param.thisObject)
                            return
                        helper_ref._show_hint_on_fragment(param.thisObject)
                    except Exception:
                        pass

            h_cls = _MepDialogsHook()
            for mname in ("onResume", "onBecomeFullyVisible"):
                try:
                    uh = hook_all(dialogs_clazz, mname, h_cls)
                    if uh is not None:
                        if isinstance(uh, (list, tuple, set)):
                            self._dialogs_hooks.extend([h for h in uh if h is not None])
                        else:
                            self._dialogs_hooks.append(uh)
                except Exception:
                    pass
        except Exception:
            pass

    def _unhook_dialogs(self):
        unhook = getattr(self.plugin, "unhook_method", None)
        if unhook is not None:
            for h in self._dialogs_hooks:
                try:
                    unhook(h)
                except Exception:
                    pass
        self._dialogs_hooks = []

    def _dismiss_hint_forever(self, top_panel, cell):
        self._set_g_bool("sub_card_dismissed", True)
        self._not_sub_verified = False
        self._recheck_on_resume = False
        self._unhook_dialogs()
        try:
            from android.view import View
            if top_panel is not None and cell is not None:
                if hasattr(top_panel, "setViewVisible"):
                    top_panel.setViewVisible(cell, False)
                else:
                    cell.setVisibility(View.GONE)
        except Exception:
            pass

    def _hide_hint_on_fragment(self, fragment):
        try:
            if fragment is None:
                return
            from hook_utils import get_private_field
            from android.view import View
            top_panel = get_private_field(fragment, "topPanelLayout")
            if top_panel is None:
                return
            cell = top_panel.findViewWithTag(self.HINT_TAG)
            if cell is not None:
                if hasattr(top_panel, "setViewVisible"):
                    top_panel.setViewVisible(cell, False)
                else:
                    cell.setVisibility(View.GONE)
        except Exception:
            pass

    def _hide_hint_now(self):
        def _ui():
            try:
                self._hide_hint_on_fragment(self._get_current_dialogs_fragment())
            except Exception:
                pass
        try:
            from android_utils import run_on_ui_thread
            run_on_ui_thread(_ui)
        except Exception:
            pass

    def _show_hint_on_fragment(self, fragment):
        try:
            if self._stopped or not self._is_main_dialogs_screen(fragment):
                return
            if self._is_globally_dismissed() or self._is_globally_subscribed():
                self._hide_hint_on_fragment(fragment)
                return
            from hook_utils import get_private_field
            from android.view import View
            top_panel = get_private_field(fragment, "topPanelLayout")
            if top_panel is None:
                return

            cell = None
            try:
                cell = top_panel.findViewWithTag(self.HINT_TAG)
            except Exception:
                cell = None

            if cell is not None:
                try:
                    if cell.getVisibility() == View.VISIBLE:
                        return
                except Exception:
                    pass

            if cell is None:
                from hook_utils import find_class
                from android_utils import OnClickListener
                hint_cls = find_class("org.telegram.ui.Cells.DialogsHintCell")
                if hint_cls is None:
                    return
                ctx = top_panel.getContext()
                if ctx is None:
                    return
                cell = hint_cls(ctx)
                try:
                    cell.setTag(self.HINT_TAG)
                except Exception:
                    pass
                try:
                    from org.telegram.ui.ActionBar import Theme
                    cell.setBackground(Theme.getSelectorDrawable(False))
                except Exception:
                    pass
                top_panel.addView(cell)

            title = self.tr("hint_title")
            sub = self.tr("hint_subtitle")
            try:
                cell.setText(title, sub, False, False)
            except Exception:
                try:
                    cell.setText(title, sub)
                except Exception:
                    pass

            from android_utils import OnClickListener
            links = self._get_links()
            url = str(links.get("channel_url") or "https://t.me/MaxExteraPlugins")

            def _on_click(v):
                self._recheck_on_resume = True
                self._open_url(url, v)

            def _on_close(v):
                self._dismiss_hint_forever(top_panel, cell)

            cell.setOnClickListener(OnClickListener(_on_click))
            try:
                cell.setOnCloseListener(OnClickListener(_on_close))
            except Exception:
                pass
            try:
                cell.updateColors()
            except Exception:
                pass
            try:
                if hasattr(top_panel, "setViewVisible"):
                    top_panel.setViewVisible(cell, True)
                else:
                    cell.setVisibility(View.VISIBLE)
            except Exception:
                pass
        except Exception:
            pass

    def _check_initial_subscription_flow(self):
        def flow():
            try:
                if self._stopped or self._is_globally_dismissed() or self._is_globally_subscribed():
                    return
                if self.is_subscribed():
                    self._set_g_bool("sub_was_subscribed", True)
                    try:
                        self.plugin.set_setting("was_subscribed", True)
                    except Exception:
                        pass
                    self._unhook_dialogs()
                    return
                if self._stopped or self._is_globally_dismissed():
                    return
                self._not_sub_verified = True
                def _ui():
                    try:
                        if self._stopped or self._is_globally_dismissed() or self._is_globally_subscribed():
                            return
                        frag = self._get_current_dialogs_fragment()
                        if frag is not None:
                            self._show_hint_on_fragment(frag)
                    except Exception:
                        pass
                from android_utils import run_on_ui_thread
                run_on_ui_thread(_ui)
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(flow, EXTERNAL_NETWORK_QUEUE, 1500)



class DeleteFromGalleryPlugin(BasePlugin):

    def on_plugin_load(self):
        self._author_helper = AuthorChannelHelper(self, icon_sticker=globals().get("__icon__", "MaxExteraPluginsStickers/23"))
        self._author_helper.on_load()
        try:
            self._setup_hook()
        except BaseException as e:
            self.log(f"[DeleteFromGallery] Hook setup error: {e}")

    def on_app_event(self, event_type):
        if hasattr(self, "_author_helper"):
            self._author_helper.on_event(event_type)

    def on_plugin_unload(self):
        if hasattr(self, "_author_helper"):
            self._author_helper.on_unload()

    def create_settings(self):
        items = []
        if hasattr(self, "_author_helper"):
            return self._author_helper.append_settings(items)
        return items

    def _setup_hook(self):
        from java.lang import Class, Integer as JInt

        plugin_ref = self
        clazz = Class.forName("org.telegram.ui.Components.ChatAttachAlertPhotoLayout")

        try:
            count_method = clazz.getDeclaredMethod("onSelectedItemsCountChanged", JInt.TYPE)
        except BaseException:
            count_method = clazz.getMethod("onSelectedItemsCountChanged", JInt.TYPE)
        count_method.setAccessible(True)

        class CountHook(MethodHook):
            def after_hooked_method(self, param):
                try:
                    layout = param.thisObject
                    count = param.args[0]
                    if count <= 0:
                        return

                    pa = getattr(layout, "parentAlert", None)
                    if pa is None:
                        return

                    menu = getattr(pa, "selectedMenuItem", None)
                    if menu is None:
                        return

                    plugin_ref._add_menu_items_if_needed(menu, layout, pa)
                except BaseException as e:
                    plugin_ref.log(f"[DeleteFromGallery] CountHook error: {e}")

        self.hook_method(count_method, CountHook())

        try:
            click_method = clazz.getDeclaredMethod("onMenuItemClick", JInt.TYPE)
            click_method.setAccessible(True)

            class ClickHook(MethodHook):
                def before_hooked_method(self, param):
                    try:
                        item_id = int(param.args[0])
                        layout = param.thisObject
                        pa = getattr(layout, "parentAlert", None)
                        if item_id == DELETE_ITEM_ID:
                            param.setResult(None)
                            plugin_ref._on_action(layout, pa, send_first=False)
                        elif item_id == SEND_AND_DELETE_ITEM_ID:
                            param.setResult(None)
                            plugin_ref._on_action(layout, pa, send_first=True)
                    except BaseException as e:
                        plugin_ref.log(f"[DeleteFromGallery] ClickHook error: {e}")

            self.hook_method(click_method, ClickHook())
        except BaseException as e:
            plugin_ref.log(f"[DeleteFromGallery] onMenuItemClick hook error: {e}")

    def _has_sub_item(self, menu, item_id: int) -> bool:
        try:
            if menu.hasSubItem(item_id):
                return True
        except BaseException:
            pass
        try:
            popup = menu.getPopupLayout()
            if popup is not None:
                ll = getattr(popup, "linearLayout", None)
                if ll is not None:
                    count = ll.getChildCount()
                    for i in range(count):
                        child = ll.getChildAt(i)
                        if child is None:
                            continue
                        if child.getId() == item_id:
                            return True
                        tag = child.getTag()
                        if tag is not None and str(tag) == str(item_id):
                            return True
        except BaseException:
            pass
        return False

    def _add_menu_items_if_needed(self, menu, layout, parent_alert):
        try:
            plugin_ref = self
            icon_res = self._get_icon_res(parent_alert)

            def on_click_action(send_first):
                try:
                    menu.closeSubMenu()
                except BaseException:
                    pass
                plugin_ref._on_action(layout, parent_alert, send_first=send_first)

            if not self._has_sub_item(menu, DELETE_ITEM_ID):
                sub_del = menu.addSubItem(DELETE_ITEM_ID, icon_res, L.g("delete_from_device"))
                if sub_del is not None:
                    try:
                        sub_del.setId(DELETE_ITEM_ID)
                        sub_del.setTag(DELETE_ITEM_ID)
                        sub_del.setOnClickListener(OnClickListener(lambda v: on_click_action(False)))
                    except BaseException:
                        pass

            if not self._has_sub_item(menu, SEND_AND_DELETE_ITEM_ID):
                sub_send = menu.addSubItem(SEND_AND_DELETE_ITEM_ID, icon_res, L.g("send_and_delete"))
                if sub_send is not None:
                    try:
                        sub_send.setId(SEND_AND_DELETE_ITEM_ID)
                        sub_send.setTag(SEND_AND_DELETE_ITEM_ID)
                        sub_send.setOnClickListener(OnClickListener(lambda v: on_click_action(True)))
                    except BaseException:
                        pass
        except BaseException as e:
            self.log(f"[DeleteFromGallery] Add menu items error: {e}")

    def _on_action(self, layout, parent_alert, send_first=False):
        now = time.time()
        if (now - getattr(self, "_last_action_time", 0.0)) < 0.8:
            return
        self._last_action_time = now

        try:
            self._perform_delete(layout, parent_alert, send_first=send_first)
        except BaseException as e:
            self.log(f"[DeleteFromGallery] Action error: {e}")

    def _get_icon_res(self, parent_alert):
        try:
            from org.telegram.messenger import R
            return R.drawable.msg_delete
        except BaseException:
            return 0

    def _get_activity(self, parent_alert):
        try:
            base_frag = getattr(parent_alert, "baseFragment", None)
            if base_frag is not None:
                act = base_frag.getParentActivity()
                if act is not None:
                    return act
        except BaseException:
            pass

        frag = get_last_fragment()
        if frag is not None:
            act = frag.getParentActivity()
            if act is not None:
                return act

        return None

    def _clean_media_controller_albums(self, valid):
        try:
            from org.telegram.messenger import MediaController
            albums = getattr(MediaController, "allMediaAlbums", None)
            if albums is None:
                return

            valid_ids = set()
            for entry in valid:
                try:
                    valid_ids.add(int(entry.imageId))
                except BaseException:
                    pass

            for album_idx in range(albums.size()):
                album = albums.get(album_idx)
                photos = getattr(album, "photos", None)
                if photos is None:
                    continue

                for photo_idx in range(photos.size() - 1, -1, -1):
                    p = photos.get(photo_idx)
                    try:
                        if int(p.imageId) in valid_ids:
                            photos.remove(photo_idx)
                    except BaseException:
                        pass
        except BaseException as e:
            self.log(f"[DeleteFromGallery] Album cleanup error: {e}")

    def _send_media(self, parent_alert):
        sent = False

        # 1. Try writeButton performClick (native send button in ChatAttachAlert)
        try:
            write_btn = get_private_field(parent_alert, "writeButton")
            if write_btn is not None:
                write_btn.performClick()
                sent = True
        except BaseException as e:
            self.log(f"[DeleteFromGallery] writeButton performClick note: {e}")

        # 2. Try doneItem performClick (tablets/alternate UI)
        if not sent:
            try:
                done_item = getattr(parent_alert, "doneItem", None)
                if done_item is not None:
                    done_item.performClick()
                    sent = True
            except BaseException as e:
                self.log(f"[DeleteFromGallery] doneItem performClick note: {e}")

        # 3. Try onWriteButtonPressed() reflection invocation
        if not sent:
            try:
                method = parent_alert.getClass().getDeclaredMethod("onWriteButtonPressed")
                method.setAccessible(True)
                method.invoke(parent_alert)
                sent = True
            except BaseException as e:
                self.log(f"[DeleteFromGallery] onWriteButtonPressed invocation note: {e}")

        # 4. Try sendPressed(boolean, int, int, long, boolean) reflection invocation
        if not sent:
            try:
                from java.lang import Long as JLong
                for m in parent_alert.getClass().getDeclaredMethods():
                    if m.getName() == "sendPressed":
                        m.setAccessible(True)
                        types = m.getParameterTypes()
                        if len(types) == 5:
                            m.invoke(parent_alert, True, 0, 0, JLong(0), False)
                            sent = True
                            break
            except BaseException as e:
                self.log(f"[DeleteFromGallery] sendPressed invocation note: {e}")

        return sent

    def _clear_selection(self, layout, parent_alert):
        def do_clear():
            try:
                if layout is not None:
                    try:
                        layout.clearSelectedPhotos()
                    except BaseException:
                        pass
                if parent_alert is not None:
                    try:
                        parent_alert.updateCountButton(0)
                    except BaseException:
                        pass
            except BaseException as e:
                self.log(f"[DeleteFromGallery] Clear selection error: {e}")

        try:
            run_on_ui_thread(do_clear)
        except BaseException:
            pass

    def _safe_notify(self, msg, is_error=False):
        def _show():
            try:
                if is_error:
                    BulletinHelper.show_error(str(msg))
                else:
                    BulletinHelper.show_info(str(msg))
            except Exception:
                pass
        run_on_ui_thread(_show)

    def _ensure_activity_result_hook(self):
        if getattr(self, "_ar_hook_installed", False):
            return
        try:
            from hook_utils import find_class
            la_cls = find_class("org.telegram.ui.LaunchActivity")
            if la_cls is None:
                return
            me = self
            class _DeleteResultHook(MethodHook):
                def after_hooked_method(self_h, param):
                    try:
                        if not param.args or len(param.args) < 2:
                            return
                        req_code = int(param.args[0])
                        res_code = int(param.args[1])
                        if req_code == 9310:
                            pending = getattr(me, "_pending_delete_valid", None)
                            me._pending_delete_valid = None
                            if res_code == -1 and pending:
                                me._clean_media_controller_albums(pending)
                                me._safe_notify(L.g("deleted_count", len(pending)), is_error=False)
                    except Exception:
                        pass
            self.hook_all_methods(la_cls, "onActivityResult", _DeleteResultHook())
            self._ar_hook_installed = True
        except Exception:
            pass

    def _execute_media_deletion(self, activity, resolver, uris, valid, sdk):
        try:
            if activity is None:
                activity = self._get_activity(None)
            if sdk >= 30:
                try:
                    from android.provider import MediaStore
                    self._ensure_activity_result_hook()
                    pi = MediaStore.createDeleteRequest(resolver, uris)
                    if activity is not None:
                        self._pending_delete_valid = list(valid)
                        activity.startIntentSenderForResult(pi.getIntentSender(), 9310, None, 0, 0, 0)
                        self._safe_notify(L.g("confirm_delete"), is_error=False)
                    else:
                        self._safe_notify(L.g("cannot_get_activity"), is_error=True)
                except BaseException as e:
                    self._pending_delete_valid = None
                    self.log(f"[DeleteFromGallery] createDeleteRequest error: {e}")
                    self._safe_notify(L.g("failed_request_delete"), is_error=True)
            else:
                def _bg_del():
                    deleted = 0
                    for i in range(uris.size()):
                        try:
                            if resolver.delete(uris.get(i), None, None) > 0:
                                deleted += 1
                        except BaseException as e:
                            self.log(f"[DeleteFromGallery] ContentResolver.delete error: {e}")

                    if deleted < len(valid):
                        for entry in valid:
                            try:
                                path = str(entry.path) if entry.path is not None else None
                                if path is None:
                                    continue
                                from java.io import File as JFile
                                f = JFile(path)
                                if f.exists() and f.delete():
                                    deleted += 1
                            except BaseException:
                                pass

                    if deleted > 0:
                        run_on_ui_thread(lambda: self._clean_media_controller_albums(valid))
                        self._safe_notify(L.g("deleted_count", deleted), is_error=False)
                    else:
                        self._safe_notify(L.g("cannot_delete_files"), is_error=True)
                threading.Thread(target=_bg_del, daemon=True).start()
        except BaseException as e:
            self.log(f"[DeleteFromGallery] Media deletion error: {e}")

    def _perform_delete(self, layout, parent_alert, send_first=False):
        from org.telegram.ui.Components import ChatAttachAlertPhotoLayout
        from org.telegram.messenger import ApplicationLoader
        from android.provider import MediaStore
        from android.content import ContentUris
        from android.os import Build
        from java.util import ArrayList as JArrayList

        menu = getattr(parent_alert, "selectedMenuItem", None)
        if menu is not None:
            try:
                menu.closeSubMenu()
            except BaseException:
                pass

        sel_photos = getattr(ChatAttachAlertPhotoLayout, "selectedPhotos", None)
        if sel_photos is None or sel_photos.isEmpty():
            self._safe_notify(L.g("no_media_selected"), is_error=True)
            return

        entries = []
        try:
            it = sel_photos.values().iterator()
            while it.hasNext():
                entries.append(it.next())
        except BaseException as e:
            self.log(f"[DeleteFromGallery] Read selectedPhotos error: {e}")

        ctx = ApplicationLoader.applicationContext
        resolver = ctx.getContentResolver()
        sdk = Build.VERSION.SDK_INT

        uris = JArrayList()
        valid = []

        for entry in entries:
            try:
                img_id = int(entry.imageId)
                if img_id <= 0:
                    continue
                is_video = bool(getattr(entry, "isVideo", False))
                base = MediaStore.Video.Media.EXTERNAL_CONTENT_URI if is_video else MediaStore.Images.Media.EXTERNAL_CONTENT_URI
                uris.add(ContentUris.withAppendedId(base, img_id))
                valid.append(entry)
            except BaseException as e:
                self.log(f"[DeleteFromGallery] URI build error: {e}")

        if uris.isEmpty():
            self._safe_notify(L.g("no_valid_media"), is_error=True)
            return

        activity = self._get_activity(parent_alert)

        if send_first:
            sent = self._send_media(parent_alert)
            if not sent:
                self._safe_notify(L.g("failed_send_media"), is_error=True)
                return

            def do_delayed_delete():
                try:
                    self._execute_media_deletion(activity, resolver, uris, valid, sdk)
                except BaseException as e:
                    self.log(f"[DeleteFromGallery] Delayed delete error: {e}")

            has_video = any(bool(getattr(e, "isVideo", False)) for e in valid)
            delay_ms = 4500 if has_video else 2500
            try:
                run_on_ui_thread(do_delayed_delete, delay_ms)
            except BaseException:
                import threading
                threading.Timer(delay_ms / 1000.0, lambda: run_on_ui_thread(do_delayed_delete)).start()
        else:
            self._clear_selection(layout, parent_alert)
            self._execute_media_deletion(activity, resolver, uris, valid, sdk)


# __DEX_BEGIN__
# PLACEHOLDER
# __DEX_END__
