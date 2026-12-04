"""تصحيح استثناءات البروكسي في ويندوز.

requests (ومعه urllib في بايثون 3.12) يحوّل كل نمط في ProxyOverride إلى تعبير نمطي يطابق بداية
الاسم فقط، فيصير نمط IPv6 مثل «[fea*]» (تضيفه برامج VPN مثل Psiphon) مجموعة أحرف تطابق أي موقع
يبدأ بـ a أو b أو c أو d أو e أو f، فيتجاوز البروكسي ويتصل مباشرة بموقع محجوب.
نطابق النمط كاملًا بـ fnmatch كما يفعل بايثون 3.13 فأحدث.
"""
import fnmatch
import sys
import urllib.request

_installed = False


def bypass_override(host, override):
    """هل يتجاوز host البروكسي حسب قائمة ProxyOverride (مفصولة بـ ;)؟"""
    host = (host or "").strip()
    if host.startswith("["):
        host = host[1:host.find("]")] if "]" in host else host[1:]
    elif host.count(":") == 1:
        host = host.split(":", 1)[0]
    host = host.lower()
    ipv6 = ":" in host
    for test in (override or "").split(";"):
        test = test.strip().lower()
        if not test:
            continue
        if test == "<local>":
            if "." not in host and not ipv6:
                return True
        elif test.startswith("[") and test.endswith("]"):
            # نمط عنوان IPv6 مثل [fe80*]: لا يطابق إلا عناوين IPv6
            if ipv6 and fnmatch.fnmatchcase(host, test[1:-1]):
                return True
        elif fnmatch.fnmatchcase(host, test):
            return True
    return False


def _registry_override():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
            if not int(winreg.QueryValueEx(k, "ProxyEnable")[0]):
                return None
            return str(winreg.QueryValueEx(k, "ProxyOverride")[0])
    except (OSError, ValueError):
        return None


def proxy_bypass(host):
    env = urllib.request.getproxies_environment()
    if env:
        return urllib.request.proxy_bypass_environment(host, env)
    override = _registry_override()
    return bool(override) and bypass_override(host, override)


def install():
    global _installed
    if _installed or sys.platform != "win32":
        return
    import requests.utils
    requests.utils.proxy_bypass = proxy_bypass
    _installed = True
