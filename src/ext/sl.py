import os

from src.utils import err_codes as uerr
from src.utils import gen as ugen

HELP = ugen.HelpObj(
    usage="",
    summary="",
    details=()
)
CMD_SPEC = ugen.CmdSpec(min_args=0, max_args=0, opts=(), flags=())


def run(data: ugen.CmdData) -> int:
    err_code = uerr.RC.ALL_GOOD
    #1/0
    print("Hello from", os.getpid(), os.getgid())
    data.exec_fn("sl", data.cwd)
    return err_code
