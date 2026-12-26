import enum

iota_cntr = 0
def iota(set_val: int | None = None):
    global iota_cntr
    if set_val is not None:
        iota_cntr = set_val
    tmp = iota_cntr
    iota_cntr += 1
    return tmp


class RC(enum.IntEnum):
    ALL_GOOD = enum.auto(0)
    FALSE = enum.auto()

    # MAIN PROGRAM
    MP_SORCERY_EXIT = enum.auto(2)
    MP_EXPD_VAL_OPT = enum.auto()
    MP_UNK_TOK = enum.auto()
    MP_INV_VAL = enum.auto()
    MP_BEAUTY_OVERLD = enum.auto()
    MP_KB_INTERR = enum.auto()
    MP_EOF = enum.auto()
    MP_FL_404 = enum.auto()
    MP_PERM_DENIED = enum.auto()
    MP_IS_A_DIR = enum.auto()
    MP_OS_ERR = enum.auto()
    MP_DECODE_ERR = enum.auto()
    MP_UNHDLD_EXC = enum.auto()
    MP_NOT_IMPLMTD = enum.auto()

    UNK_ERR = enum.auto(20)
    UNK_FATAL = enum.auto()

    # CONFIG ERRORS
    CFG_INV_TYP = enum.auto(30)
    CFG_FL_404 = enum.auto()
    CFG_PERM_DENIED = enum.auto()
    CFG_IS_A_DIR = enum.auto()
    CFG_OS_ERR = enum.auto()
    CFG_DECODE_ERR = enum.auto()
    CFG_SYN_ERR = enum.auto()

    BEAUTY_OVERLD = enum.auto(50)

    # PARSING ERRORS
    NO_CLOSING_QUOTE = enum.auto(100)
    LONE_B_SLASH = enum.auto()
    UNRECOGD_CMD_SEPR = enum.auto()

    # CWD ERRORS (YOINKED, INACCESSIBLE, ETC.)
    CWD_YOINKED = enum.auto(150)
    CWD_PERM_DENIED = enum.auto()
    CWD_OS_ERR = enum.auto()

    # INTERPRETER ERRORS
    BAD_CMD = enum.auto(200)
    INV_CMD = enum.auto()
    NO_CMD_FN = enum.auto()
    NO_CMD_SPEC = enum.auto()
    NO_HELP_OBJ = enum.auto()
    UNCALLABLE_CMD_FN = enum.auto()
    INV_NUM_PARAMS = enum.auto()
    INV_CMD_SPEC = enum.auto()
    INV_HELP_OBJ = enum.auto()
    CMD_SYN_ERR = enum.auto()
    CANT_LD_CMD_MOD = enum.auto()
    CANT_FORK_PROC = enum.auto()
    EXPD_VAL_OPT = enum.auto()
    EXPD_SUB_CMD = enum.auto()
    INV_SUB_CMD = enum.auto()
    INSUFF_ARGS = enum.auto()
    UNEXPD_ARGS = enum.auto()
    INV_OPTS_FLAGS = enum.auto()
    RECUR_ERR = enum.auto()
    CMD_RNTIME_ERR = enum.auto()
    CMD_SYS_EXIT = enum.auto()
    RET_CODE_UNPACK_FAIL = enum.auto()
    CANT_OBTAIN_EXC_INFO = enum.auto()
    EXCEP_EXISTANCE_UNPACK_FAIL = enum.auto()
    CMD_RETD_NON_INT = enum.auto()
    RET_INT_TOO_LARGE = enum.auto()
    KB_INTERR = enum.auto()
    EOF = enum.auto()
    CMD_STATUS_UNPACK = enum.auto()
    UNEXPD_STDOUT_REDIRN_PARAM = enum.auto()
    UNEXPD_STDERR_REDIRN_PARAM = enum.auto()
    EXPD_STDOUT_REDIRN_PARAM = enum.auto()
    EXPD_STDERR_REDIRN_PARAM = enum.auto()
    EXPD_SIMP_CMD = enum.auto()
    TOO_MANY_OPEN_FLS = enum.auto()
    NOT_IMPLMTD = enum.auto()

    # ENVIRONMENT VARIABLE CODES
    ENV_VAR_INV_TYP = enum.auto(300)
    ENV_VAR_INV_NM = enum.auto()
    ENV_UNK_VAR = enum.auto()
    CORRUPTED_ENV_TBL = enum.auto()

    # COMMON COMMAND ERRORS
    INV_USAGE = enum.auto(400)
    OS_ERR = enum.auto()
    FL_404 = enum.auto()
    DIR_404 = enum.auto()
    FL_DIR_404 = enum.auto()
    FL_EXISTS = enum.auto()
    DIR_EXISTS = enum.auto()
    FL_DIR_EXISTS = enum.auto()
    IS_A_FL = enum.auto()
    IS_A_DIR = enum.auto()
    NOT_A_FL = enum.auto()
    NOT_A_DIR = enum.auto()
    NO_SPACE_ON_DEV = enum.auto()
    PERM_DENIED = enum.auto()
    EXPD_STDIN_OR_ARGS = enum.auto()
    CANT_CAST_VAL = enum.auto()
    INV_OPT_FMT = enum.auto()
    INV_VAL_OPT = enum.auto()
    DECODE_ERR = enum.auto()
    INT_OVERFLOW = enum.auto()

    # TMP
    PLACEHOLDER = enum.auto(10000)


class TestCodes(enum.IntEnum):
    ALL_GOOD = enum.auto(0)
    PROB = enum.auto()
