import os
import sys
import typing as ty

from src.parser import intl as pint

if ty.TYPE_CHECKING:
    from src.intrpr import intl as iint


class CfgDefaults:
    def __init__(self) -> None:
        self.PTH: tuple[str, ...] = (USR_EXT_PTH, *SYS_EXT_PTHS, EXT_PTH)
        self.ALIASES: dict[str, str] = {}
        self.LN_MODE: str = "emacs"

    @staticmethod
    def PROMPT(intrpr_vars: "iint.IntrprTbl") -> str:
        if intrpr_vars["LAST_RET"] != 0:
            err = f"{ANSI_RED_4}•!?{ANSI_RESET}"
        else:
            err = f"{ANSI_GREEN_4}•{ANSI_RESET}"
        return f"┌ {err} {usr}@{host} {cwd}\n└─❯ "


class CfgValidVals:
    def __init__(self) -> None:
        self.LN_MODE = {"emacs", "vi", "raw"}


VER = "0.5"
TAB_SZ = 2

CFG_DEFAULTS = CfgDefaults()
CFG_VALID_VALS = CfgValidVals()

RUN_PTH = os.path.dirname(os.path.abspath(sys.argv[0]))
BIN_PTH = os.path.join(RUN_PTH, "bin")
USR_BIN_PTH = os.path.join(os.path.expanduser("~"), "bin")
SYS_BIN_PTHS = (
    os.path.join(os.sep, "usr", "bin"),
    os.path.join(os.sep, "usr", "sbin"),
    os.path.join(os.sep, "usr", "local", "bin"),
    os.path.join(os.sep, "usr", "local", "sbin"),
    os.path.join(os.sep, "bin"),
    os.path.join(os.sep, "sbin"),
)
EXT_PTH = os.path.join(RUN_PTH, "ext")
USR_EXT_PTH = os.path.join(os.path.expanduser("~"), "ext")
SYS_EXT_PTHS = (
    os.path.join(os.sep, "ext"),
    os.path.join(os.sep, "usr", "ext"),
)
CFG_FL = os.path.join(RUN_PTH, "cfg.py")
BUILTIN_PTH = os.path.join(RUN_PTH, "intrpr", "builtins")
HIST_FL = os.path.join(RUN_PTH, "quark_hist.txt")
LOG_FL = os.path.join(RUN_PTH, "quark.log")

SP_CHRS = pint.LOGI_OPS + pint.DATA_OPS + pint.CMD_SEPRS + pint.GLOB_CHS

ANSI_RESET = "\x1b[0m"
ANSI_BOLD = "\x1b[1m"
ANSI_BLINK_4 = "\x1b[5m"
ANSI_BLUE_4 = "\x1b[94m"
ANSI_CLS_4 = "\x1b[H\x1b[J"
ANSI_CYAN_4 = "\x1b[96m"
ANSI_GREEN_4 = "\x1b[92m"
ANSI_HEADER_4 = "\x1b[95m"
ANSI_RED_4 = "\x1b[91m"
ANSI_UNDERLINE_4 = "\x1b[4m"
ANSI_YELLOW_4 = "\x1b[93m"
ANSI_BOLD_RED_4 = ANSI_BOLD + ANSI_RED_4
ANSI_BOLD_YELLOW_4 = ANSI_BOLD + ANSI_YELLOW_4
ANSI_ERASE_CUR_TO_EOL = "\x1b[0K"
ANSI_ERASE_FULL_LN = "\x1b[2K"


# For default prompt value
usr = f"{ANSI_BLUE_4}!u{ANSI_RESET}"
host = f"{ANSI_YELLOW_4}!h{ANSI_RESET}"
cwd = f"{ANSI_GREEN_4}!P{ANSI_RESET}"
