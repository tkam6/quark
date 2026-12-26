import runpy as rp
import traceback as tb
import typing as ty

from src.utils import consts as ucon
from src.utils import err_codes as uerr
from src.utils import gen as ugen

if ty.TYPE_CHECKING:
    from src.intrpr import intl as iint


class Cfg(ty.NamedTuple):
    prompt: "str | ty.Callable[[iint.IntrprTbl], str]"
    pth: tuple[str, ...]
    aliases: dict[str, str]
    ln_mode: str


def sandbox_runpy(fl: str) -> dict[str, ty.Any] | int:
    """
    Actually get the config from the configuration file.
    I don't know if this is actually sandboxing the load of the config file.
    Need to test. TODO!

    :param fl: Configuration filepath.
    :type fl: str

    :returns: Config module's globals dictionary.
    :rtype: dict[str, typing.Any] | int
    """
    try:
        return rp.run_path(fl)
    except FileNotFoundError:
        return uerr.RC.CFG_FL_404
    except PermissionError:
        return uerr.RC.CFG_PERM_DENIED
    # For a directory without __init__.py, it reports ImportError
    except (ImportError, IsADirectoryError):
        return uerr.RC.CFG_IS_A_DIR
    except OSError:
        return uerr.RC.CFG_OS_ERR
    # UnicodeDecodeError is unneeded, I think, because only SyntaxError is raised
    except UnicodeDecodeError:
        return uerr.RC.CFG_DECODE_ERR
    except SyntaxError:
        return uerr.RC.CFG_SYN_ERR
    except Exception as e:
        ugen.fatal_Q(
            f"{e.__class__.__name__} during config load",
            exc_txt=tb.format_exc(),
        )


def err_typ_repo(key: str, expd_typs: tuple[type, ...], got_typ: type) -> None:
    comma_sepd = ", ".join(f"'{i.__name__}'" for i in expd_typs[: -1])
    or_sepd = f"{' or ' if comma_sepd else ''}'{expd_typs[-1].__name__}'"
    expd_str = comma_sepd + or_sepd
    ugen.err_Q(
        f"(config) Expected {expd_str}, got '{got_typ.__name__}' for key '{key}'"
    )
    ugen.info_Q(f"(config) Using default value for '{key}'")


def get_cfg(cfg_fl: str | None) -> Cfg:
    """
    TODO: Fill up!
    ???

    :returns: Config object containing values from the config file, if valid,
              else default values.
    :rtype: Cfg
    """
    aliases: dict[str, str]

    ln_mode = ucon.Defaults.LN_MODE
    prompt = ucon.Defaults.PROMPT
    pth = ucon.Defaults.PTH
    aliases = {}

    cfg = sandbox_runpy(ucon.CFG_FL if cfg_fl is None else cfg_fl)
    if isinstance(cfg, int):
        if cfg_fl is None:
            return Cfg(ln_mode=ln_mode, prompt=prompt, pth=pth, aliases=aliases)
        if cfg == uerr.RC.CFG_FL_404:
            ugen.fatal_Q(f"Cannot locate config: {cfg_fl!r}", ret=uerr.RC.MP_FL_404)
        elif cfg == uerr.RC.CFG_PERM_DENIED:
            ugen.fatal_Q(f"Access denied to config: {cfg_fl!r}", ret=uerr.RC.MP_PERM_DENIED)
        elif cfg == uerr.RC.CFG_IS_A_DIR:
            ugen.fatal_Q(f"Config is a directory: {cfg_fl!r}", ret=uerr.RC.MP_IS_A_DIR)
        elif cfg == uerr.RC.CFG_OS_ERR:
            ugen.fatal_Q(f"Cannot load custom config (OS error): {cfg_fl!r}", ret=uerr.RC.MP_OS_ERR)
        elif cfg == uerr.RC.CFG_DECODE_ERR:
            ugen.fatal_Q(f"Config does not appear to contain text: {cfg_fl!r}", ret=uerr.RC.MP_DECODE_ERR)
        elif cfg == uerr.RC.CFG_SYN_ERR:
            ugen.fatal_Q(f"Syntax error in config: {cfg_fl!r}", ret=uerr.RC.MP_DECODE_ERR)

    print(cfg)
    for key in cfg:
        val = cfg[key]
        # To continue outer loop when checking iterable values
        valid_val = True

        # Callables and strings for prompt variable
        if key == "PROMPT":
            if not (isinstance(val, str) or callable(val)):
                err_typ_repo(key, expd_typs=(str, callable), got_typ=type(val))
                continue
            prompt = val

        # Tuple of strings for PATH variable
        elif key == "PTH":
            if not isinstance(val, tuple):
                err_typ_repo(key, expd_typs=(tuple,), got_typ=type(val))
                continue
            for i in val:
                if not isinstance(i, str):
                    ugen.err_Q(f"Expected 'str' values in value of '{key}'")
                    valid_val = False
                    break
            if not valid_val:
                continue
            pth = val

        # Dict of string: string pairs for aliases
        elif key == "ALIASES":
            if not isinstance(val, dict):
                err_typ_repo(key, expd_typs=(dict,), got_typ=type(val))
                continue
            for k, v in val.items():
                if not isinstance(k, str) or not isinstance(v, str):
                    ugen.err_Q(f"Expected 'str: str' values in value of {key}")
                    valid_val = False
                    break
            if not valid_val:
                continue
            aliases = val

        elif key == "LN_MODE":
            if not isinstance(val, str):
                err_typ_repo(key, expd_typs=(str,), got_typ=type(val))
                continue
            if val not in ucon.ValidVals.LN_MODE:
                ugen.err_Q(f"Invalid line mode: '{val}'")
                break
            ln_mode = val

    return Cfg(ln_mode=ln_mode, prompt=prompt, pth=pth, aliases=aliases)
