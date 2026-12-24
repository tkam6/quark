import atexit
import errno
import io
import multiprocessing as mp
import multiprocessing.shared_memory as mpshm
import os
import os.path as ospth
import pickle as pi
import pwd
import re
import select as sel
import signal as sig
import struct as st
import sys
import time
import traceback as tb
import typing as ty

from src.intrpr import cfg_mgr as cmgr
from src.intrpr import cmd_reslvr as icrsr
from src.intrpr import internals as iint
from src.intrpr import params as iparam
from src.parser import ast_nodes as past
from src.parser import eng as peng
from src.utils import consts as uconst
from src.utils import debug as udeb
from src.utils import err_codes as uerr
from src.utils import gen as ugen

if ty.TYPE_CHECKING:
    from src.parser import internals as pint

TH_TokGrp = tuple[list[str], "pint.SpChr"]
TH_CmdFn = ty.Callable[[ugen.CmdData], int]
TH_GetCmdRes = tuple[TH_CmdFn, ugen.CmdSpec]


class Intrpr:
    def __init__(
            self,
            cfg: cmgr.Cfg,
            pre_ld_ext_cmds: bool,
            stdout_ansi: bool,
            stderr_ansi: bool,
            debug_time_expo: int,
            log_lvl: int,
        ) -> None:
        self.ext_cached_cmds: dict[str, iint.CmdCacheEntry]

        # Interpreter initialisation time start
        _t_intrpr_init = time.perf_counter_ns()

        ugen.warn_Q("Exercise caution when running untrusted commands")

        self.GET_CMD_ERR_MSG_MAP = {
            uerr.RC.BAD_CMD: "Bad command",
            uerr.RC.INV_CMD: "Invalid command file",
            uerr.RC.NO_CMD_FN: "Missing command function",
            uerr.RC.NO_CMD_SPEC: "Missing command spec",
            uerr.RC.NO_HELP_OBJ: "Missing help object",
            uerr.RC.UNCALLABLE_CMD_FN: "Uncallable command function",
            uerr.RC.INV_NUM_PARAMS: "Bad function argument count",
            uerr.RC.INV_CMD_SPEC: "Bad command spec",
            uerr.RC.INV_HELP_OBJ: "Bad help object",
            uerr.RC.RECUR_ERR: "Recursion limit exceeded",
            uerr.RC.CMD_SYN_ERR: "Syntax error",
            uerr.RC.CANT_LD_CMD_MOD: "Load failed",
        }
        self.usr_dir = os.path.expanduser("~")
        self.uid = str(os.getuid())
        self.usernm = pwd.getpwuid(int(self.uid)).pw_name
        self.is_usr_root = (self.uid == "0")

        # See src.intrpr.internals.EnvTbl for memory layout
        # Memory per variable entry = 8192B = 8KiB
        #     Length of key   = 8B
        #     Length of value = 8B
        #     Key             = 128B
        #     Value           = 8048B
        self.SHM_SZ = 819272
        self.shm = mpshm.SharedMemory(
            create=True,
            track=True,
            size=self.SHM_SZ,
        )
        self.lock = mp.RLock()
        atexit.register(self.shm.close)

        self.ext_cached_cmds = {}
        self.cfg = cfg
        self.stdout_ansi = stdout_ansi
        self.stderr_ansi = stderr_ansi
        self.debug_time_expo = debug_time_expo
        self.log_lvl = log_lvl
        self.intrpr_vars = iint.IntrprTbl()
        self.env_vars = iint.EnvTbl(self.shm, self.lock)
        self.parser = peng.Parser()
        self.cmd_reslvr = icrsr.CmdReslvr(
            self.ext_cached_cmds,
            self.debug_time_expo,
        )
        self._last_bad_prompt_obj = None

        self.intrpr_vars["_USR_DIR_"] = str(self.usr_dir)
        self.intrpr_vars["_PREV_CWD_"] = os.getcwd()
        self.intrpr_vars["LAST_RET"] = uerr.RC.ALL_GOOD

        #try:
        #    os.chdir(udeb.TMP_DIR)
        #except FileNotFoundError:
        #    pass
        #except PermissionError:
        #    pass
        #except OSError:
        #    pass

        self.use_cfg()

        if pre_ld_ext_cmds:
            # DEBUG: Pre-load external modules time start
            _t_pre_ld = time.perf_counter_ns()
            self.ld_all_ext_mods()
            # DEBUG: Pre-load external module time end
            _t_pre_ld = time.perf_counter_ns() - _t_pre_ld
            ugen.debug_Q(
                ugen.fmt_d_stmt(
                    "time",
                    "preload ext",
                    self.fmt_t_ns(_t_pre_ld),
                )
            )

        # Interpreter initialisation time end
        _t_intrpr_init = time.perf_counter_ns() - _t_intrpr_init

        ugen.debug_Q(
            ugen.fmt_d_stmt(
                "time",
                "init intrpr",
                self.fmt_t_ns(_t_intrpr_init),
            )
        )

    def fmt_t_ns(self, ns: int) -> str:
        return ugen.fmt_t_ns(self.debug_time_expo, ns)

    def use_cfg(self) -> None:
        self.intrpr_vars.set("PROMPT", self.cfg.prompt, protected=True)
        self.intrpr_vars.set("ALIASES", self.cfg.aliases, protected=True)
        expansions = {
            "@bin": uconst.PY_PTH,
            "@run": uconst.RUN_PTH,
        }
        pths = []
        for pth in self.cfg.pth:
            matches = [ex for ex in expansions if pth.startswith(ex)]
            if matches:
                pth = re.sub(f"^{matches[0]}", expansions[matches[0]], pth)
            pths.append(os.path.abspath(ospth.realpath(ospth.expanduser(pth))))
        self.intrpr_vars.set("PTH", tuple(pths), protected=True)

    def ld_all_ext_mods(self) -> None:
        pths = self.intrpr_vars["PTH"]
        # What the fuck is this?
        for pth in pths:
            pth = ospth.realpath(ospth.expanduser(pth))
            try:
                for i in os.scandir(pth):
                    if ospth.isdir(i):
                        continue
                    if not i.name.endswith(".py"):
                        continue
                    if i.name == "__init__.py":
                        continue
                    tmp = self.cmd_reslvr.get_ext_cmd(
                        ospth.splitext(i.name)[0],
                        ext_cached_cmds=self.ext_cached_cmds,
                        pths=pths
                    )
                    if isinstance(tmp, int):
                        continue
                    ugen.info_Q(f"loaded {i.path}")
            except FileNotFoundError:
                ugen.warn_Q(f"No such directory: \"{pth}\"")
            except NotADirectoryError:
                ugen.warn_Q(f"Not a directory: \"{pth}\"")
            except PermissionError:
                ugen.warn_Q(f"Access denied; cannot load modules: \"{pth}\"")
            except OSError as e:
                ugen.warn_Q(f"OS error; {e.strerror}")

    def get_cmd(
            self,
            cmd_nm: str,
            ext_cached_cmds: dict[str, iint.CmdCacheEntry],
            cmd_reslvr: icrsr.CmdReslvr,
            intrpr_vars: iint.IntrprTbl,
        ) -> tuple[
                ty.Callable[[ugen.CmdData], int],
                ugen.CmdSpec,
                str
            ] | int:
        builtin_cmd = self.cmd_reslvr.get_builtin_cmd(cmd_nm)
        if isinstance(builtin_cmd, tuple):
            return (*builtin_cmd, "built-in")

        ext_cmd = self.cmd_reslvr.get_ext_cmd(
            cmd_nm,
            intrpr_vars["PTH"],
            ext_cached_cmds,
        )
        if isinstance(ext_cmd, int):
            return ext_cmd
        return (*ext_cmd, "external")

    def cmd_resln(self, cmd_nm: str) -> iint.CmdReslnRes | int | None:
        # DEBUG: Command resolution time start
        _t_cmd_resln = time.perf_counter_ns()

        err_code = uerr.RC.ALL_GOOD
        get_cmd_res = self.get_cmd(
            cmd_nm,
            self.ext_cached_cmds,
            self.cmd_reslvr,
            self.intrpr_vars,
        )
        if cmd_nm == "snoo":
            snoo_obj = iint.Snoo()
            return iint.CmdReslnRes(snoo_obj.run, snoo_obj.CMD_SPEC, "built-in")
        if isinstance(get_cmd_res, int):
            # If command name is in alias list, then don't print an error
            # message because aliases are handled elsewhere
            if cmd_nm in self.intrpr_vars["ALIASES"]:
                return get_cmd_res
            # Write error message to current STDERR
            err_msg = self.GET_CMD_ERR_MSG_MAP.get(get_cmd_res, "? Missing error message")
            err_code = err_code or get_cmd_res
            ugen.err_Q(f"{err_msg}: '{cmd_nm}'")
            return get_cmd_res

        # DEBUG: Command resolution time end
        _t_cmd_resln = time.perf_counter_ns() - _t_cmd_resln
        ugen.debug_Q(
            ugen.fmt_d_stmt(
                "time",
                "cmd resolve",
                self.fmt_t_ns(_t_cmd_resln)
            )
        )

        return iint.CmdReslnRes(*get_cmd_res)

    def child_proc(
            self,
            cmd_fn: TH_CmdFn,
            data: ugen.CmdData,
            wout: int,
            werr: int,
            wother: int,
            stdout_obj: io.TextIOBase,
            stderr_obj: io.TextIOBase,
        ) -> ty.NoReturn:
        os.dup2(wout, 1)        # Redirect STDOUT to write end of pipe wout
        os.dup2(werr, 2)        # Redirect STDERR to write end of pipe werr
        os.close(wout)
        os.close(werr)

        excep = None
        cmd_ret = uerr.RC.ALL_GOOD
        try:
            cmd_ret = self.rn_cmd_fn(cmd_fn, data)
        except Exception as e:
            excep = e
            cmd_ret = uerr.RC.CMD_RNTIME_ERR
        except KeyboardInterrupt:
            cmd_ret = uerr.RC.KB_INTERR
        except BaseException as e:
            excep = e
            cmd_ret = uerr.RC.CMD_RNTIME_ERR
        exceps_raised = excep is not None

        if not isinstance(cmd_ret, int):
            cmd_ret = uerr.RC.CMD_RETD_NON_INT
        # 2 ** 31 = 2147483648
        elif not -2147483648 <= cmd_ret < 2147483648:
            cmd_ret = uerr.RC.RET_INT_TOO_LARGE
        # Pass data:
        # 1. Command return code
        # 2. If any exceptions were raised:
        #       3. Length of traceback string
        #       4. Constructed traceback string
        os.write(wother, st.pack("!i", cmd_ret))
        os.write(wother, st.pack("!?", exceps_raised))
        if exceps_raised:
            pickled_excep = pi.dumps(iint.ExcepWNoLoss(excep))
            os.write(wother, st.pack("!Q", len(pickled_excep)))
            iint.write_to_fd(wother, pickled_excep)
        os.close(wother)

    def rd_and_unpack(self, fd: int, fmt_str: str, expd_bytes: int) -> ty.Any:
        packed_obj = iint.rd_from_fd(fd, expd_bytes)
        try:
            return st.unpack(fmt_str, packed_obj)[0]
        except st.error:
            # ugen.crit_Q(f"Expected {expd_bytes}-byte unpack ({fmt_str})")
            return

    def retrieve_excep(self, fd: int) -> iint.ExcepWNoLoss | None:
        # 8B for length of pickled exception
        pickled_excep_len = self.rd_and_unpack(fd, "!Q", 8)
        if not isinstance(pickled_excep_len, int):
            return
        # Read "length of pickled exception" bytes for actual pickled exception
        pickled_excep = iint.rd_from_fd(fd, pickled_excep_len)
        if isinstance(pickled_excep, bytes):
            return pi.loads(pickled_excep)
        return None

    def stream_data(
            self,
            fds_w_disp_objs: dict[int, io.TextIOBase],
            chunk_sz: int,
        ) -> None:
        poller = sel.poll()
        open_fds = set(fds_w_disp_objs.keys())
        for fd in fds_w_disp_objs:
            poller.register(fd, sel.POLLHUP | sel.POLLIN)
        while open_fds:
            evts = poller.poll()
            for fd, evt in evts:
                # Event when pipe has data
                if evt & sel.POLLIN:
                    chunk = os.read(fd, chunk_sz)
                    if not chunk:
                        continue
                    fds_w_disp_objs[fd].write(chunk.decode())
                # Pipe close event
                if evt & sel.POLLHUP:
                    # I've seen KeyError at this place once... don't know why,
                    # but I'm adding in checks to make sure the program doesn't
                    # crash
                    poller.unregister(fd)
                    open_fds.remove(fd) if fd in open_fds else None

    def _get_ret_code_and_exceps_from_parent(self, rother: int, cmd_nm: str):
        to_ret = []

        # 4B for command return code
        ret_code = self.rd_and_unpack(rother, "!i", 4)
        to_ret.append(ret_code)
        if ret_code is None:
            return to_ret
        # 1B for bool on if any exceptions were raised
        exceps_raised = self.rd_and_unpack(rother, "!?", 1)
        to_ret.append(exceps_raised)
        if exceps_raised is None:
            return to_ret
        if not exceps_raised:
            return to_ret
        # See retrieve_excep(...)
        excep_wrap = self.retrieve_excep(rother)
        to_ret.append(excep_wrap)
        return to_ret

    def exec_cmd_fn(
            self,
            cmd_fn: TH_CmdFn,
            cmd_src: str,
            data: ugen.CmdData,
            stdout_obj: io.TextIOBase,
            stderr_obj: io.TextIOBase,
        ) -> iint.CmdCompdObj:
        err_code = uerr.RC.ALL_GOOD
        pid = 0
        cmd_nm = data.cmd_nm

        # Linux only supports 8-bit uints for return codes;
        # So error codes are sent from child via wother pipe and read in parent
        # via rother

        # It's assumed that cmd_src can only be one of two values, "external"
        # and "built-in"
        if cmd_src == "external":
            ugen.debug_Q(ugen.fmt_d_stmt("exec", "resolved to external command"))

            child_pid = [0]
            count = [0]
            def _fwd_sigint(signum, frame):
                count[0] += 1
                sigval = sig.SIGINT if count[0] < 2 else sig.SIGKILL
                try:
                    os.killpg(child_pid[0], sigval)
                    ugen.info_Q(f"\n{"SIGINT" if sigval == sig.SIGINT else "SIGKILL"}ed child with PID {child_pid[0]}")
                except ProcessLookupError:
                    pass

            old_hdlr = sig.signal(sig.SIGINT, _fwd_sigint)
            try:
                # *out   -> for child STDOUT stream
                # *err   -> for child STDERR stream
                # *other -> for communication with interpreter process
                rout, wout = os.pipe()
                rerr, werr = os.pipe()
                rother, wother = os.pipe()
                pid = os.fork()
            except OSError as e:
                sig.signal(sig.SIGINT, old_hdlr)
                if e.errno == errno.EMFILE:
                    txt = f"Cannot fork for {cmd_nm!r}: too many open files",
                    ugen.crit_Q(txt, exc_txt=(txt + "\n" + tb.format_exc()))
                    err_code = uerr.RC.TOO_MANY_OPEN_FLS
                    return iint.CmdCompdObj(err_code=err_code)
                raise

            # Child process
            if pid == 0:
                exit_code = 0
                try:
                    os.setpgid(0, 0)
                    sig.signal(sig.SIGINT, sig.default_int_handler)
                    os.close(rout)
                    os.close(rerr)
                    os.close(rother)
                    self.child_proc(cmd_fn, data, wout, werr, wother, stdout_obj, stderr_obj)
                    sys.stdout.flush()
                    sys.stderr.flush()
                except BaseException:
                    exit_code = 1
                # wout, werr, wother are closed in child_proc(...)
                os._exit(exit_code)

            # Parent process
            else:
                try:
                    child_pid[0] = pid
                    try:
                        os.setpgid(pid, pid)
                    except OSError:
                        pass

                    os.close(wout)
                    os.close(werr)
                    os.close(wother)
                    # Stream STDOUT and STDERR from child
                    self.stream_data({rout: stdout_obj, rerr: stderr_obj}, 4096)
                    os.close(rout)
                    os.close(rerr)
                    tmp = self._get_ret_code_and_exceps_from_parent(rother, data.cmd_nm)
                    os.close(rother)

                    ret_code = tmp[0]
                    exceps_raised = tmp[1] if ret_code is not None else None
                    excep_wrap = tmp[2] if exceps_raised is not None and exceps_raised else None
                    if tmp[0] is None:
                        ugen.crit_Q(f"Could not unpack return code for {cmd_nm!r}")
                        ret_code = uerr.RC.RET_CODE_UNPACK_FAIL
                    elif tmp[1] is None:
                        ugen.crit_Q(f"Could not determine existence of exceptions for {cmd_nm!r}")
                        ret_code = uerr.RC.RET_CODE_UNPACK_FAIL
                    elif tmp[1] and tmp[2] is None:
                        ugen.crit_Q(f"Could not obtain exception info for {cmd_nm!r}")
                        ret_code = uerr.RC.CANT_OBTAIN_EXC_INFO

                    if ret_code == uerr.RC.RET_INT_TOO_LARGE:
                        ugen.crit_Q(f"Return code exceeds 32-bit integer limit for {cmd_nm!r}")
                    elif ret_code == uerr.RC.CMD_RETD_NON_INT:
                        ugen.crit_Q(f"Non-integer return code for {cmd_nm!r}")
                    elif ret_code == uerr.RC.CMD_RNTIME_ERR:
                        excep_wrap = tmp[2]
                        excep_nm = excep_wrap.e.__class__.__name__
                        excep_str = str(excep_wrap.e)
                        tb_msg = "".join(excep_wrap.exc_txt)
                        txt = f"Unhandled exception {excep_nm} in (external) {cmd_nm!r}: {excep_str}"
                        ugen.crit_Q(txt, exc_txt=(txt + "\n" + tb_msg + f"{excep_nm}: {excep_str}"))

                    err_code = err_code or ret_code

                finally:
                    sig.signal(sig.SIGINT, old_hdlr)
                    for fd in (rout, rerr, rother):
                        try:
                            os.close(fd)
                        except OSError:
                            pass
                    try:
                        os.waitpid(pid, 0)
                    except ChildProcessError:
                        pass

        # Built-in command; run in same process as interpreter
        elif cmd_src == "built-in":
            ugen.debug_Q(ugen.fmt_d_stmt("exec", "resolved to built-in command"))
            try:
                cmd_ret = self.rn_cmd_fn(cmd_fn, data)
            except Exception as e:
                cmd_ret = uerr.RC.CMD_RNTIME_ERR
                txt = f"Unhandled exception {e.__class__.__name__} in (built-in) {cmd_nm!r}: {e}"
                ugen.crit_Q(txt, exc_txt=(txt + "\n" + tb.format_exc()))
            except KeyboardInterrupt:
                cmd_ret = uerr.RC.KB_INTERR
            err_code = err_code or cmd_ret

        return iint.CmdCompdObj(err_code=err_code)

    def exec_cmd(
            self,
            cmd_nm: str,
            cmd_fn: TH_CmdFn,
            cmd_spec: ugen.CmdSpec,
            cmd_src: str,
            params: list[past.Param],
            is_tty: bool,
            stdin: str,
            stdout_obj: io.TextIOBase,
            stderr_obj: io.TextIOBase,
        ) -> iint.CmdCompdObj:
        tmp = iparam.classi_params(cmd_nm, params, cmd_spec)
        if isinstance(tmp, int):
            return iint.CmdCompdObj(tmp)
        sub_cmd, args, opts, flags, arg_idxs, opt_idxs, flag_idxs = tmp

        try:
            term_sz = os.get_terminal_size()
        except OSError:
            term_sz = None
        if cmd_src == "built-in":
            intrpr_vars_cp = self.intrpr_vars
        else:
            intrpr_vars_cp = self.intrpr_vars.crt_cp()

        data = ugen.CmdData(
            cmd_nm=cmd_nm,
            sub_cmd=sub_cmd,
            args=tuple(args),
            opts=opts,
            flags=tuple(flags),
            arg_idxs=arg_idxs,
            opt_idxs=opt_idxs,
            flag_idxs=flag_idxs,
            cmd_reslvr=self.cmd_reslvr,
            intrpr_vars=intrpr_vars_cp,
            env_vars=self.env_vars,
            ext_cached_cmds=self.ext_cached_cmds,
            term_sz=term_sz,
            is_tty=is_tty,
            stdin=stdin,
            exec_fn=self.exec,
        )
        return self.exec_cmd_fn(cmd_fn, cmd_src, data, stdout_obj, stderr_obj)

    def exec_cmd_expr(
            self,
            cmd_expr: past.CmdExpr,
            cwd: str,
            stdin: str,
        ) -> int | str:
        # DEBUG: Expression execute time start
        _t_exec_expr = time.perf_counter_ns()

        syn_chk_res = self.syn_chk(cmd_expr)
        if syn_chk_res:
            return syn_chk_res

        err_code = uerr.RC.ALL_GOOD
        skip = 0
        # Empty command, and cmd_expr will ALWAYS have one SimpCmd object in
        # simp_cmds list, even if the input line was empty
        if not cmd_expr.simp_cmds[0].params:
            return self.intrpr_vars["LAST_RET"]

        ugen.debug_Q(ugen.fmt_d_stmt("gen", "exec expr", cmd_expr))

        for i, simp_cmd in enumerate(cmd_expr):
            if skip:
                skip -= 1
                continue

            op = cmd_expr.get_op(i)
            params = simp_cmd.params
            # Resolve command
            cmd_nm = params[0].val
            params = params[1 :]
            aliases = self.intrpr_vars["ALIASES"]
            cmd_resln_res = self.cmd_resln(cmd_nm)
            if cmd_nm in aliases:
                params_cp = list(params)
                for i, param in enumerate(params_cp):
                    if isinstance(param, past.Quoted):
                        params_cp[i] = param.quote + param.val + param.quote
                        continue
                    params_cp[i] = param.val
                # If a string is returned, it means command is an alias
                return aliases[cmd_nm] + " " + " ".join(params_cp)

            if isinstance(cmd_resln_res, int):
                return cmd_resln_res
            cmd_fn = cmd_resln_res.cmd_fn
            cmd_spec = cmd_resln_res.cmd_spec
            cmd_src = cmd_resln_res.cmd_src

            is_tty = True
            is_pipe = isinstance(op, past.Pipe)
            is_redir_stdout = isinstance(op, past.RedirSTDOUT)
            is_redir_stderr = isinstance(op, past.RedirSTDERR)
            old_stdout = stdout_obj = sys.stdout
            old_stderr = stderr_obj = sys.stderr

            # I don't know what the problem is, but I have to do those to make
            # piping work for expressions involving built-in commands
            if is_pipe or is_redir_stdout or is_redir_stderr:
                is_tty = False
            # Pipe
            if is_pipe:
                buf_stdout = io.StringIO()
                stdout_obj = buf_stdout
                if cmd_src == "built-in":
                    sys.stdout = buf_stdout
            # Redirect STDOUT
            elif is_redir_stdout:
                # get_simp_cmd can be called without worry because the syntax
                # is guaranteed to be ok, checked by syn_chk at the start of
                # this method. So, there shall be atleast one element in
                # parameter list of the SimpCmd objects
                redir_param = cmd_expr.get_simp_cmd(i + 1).get_param(0)
                redir_flnm = redir_param.val
                err_msg_head = "redirect STDOUT failed"
                try:
                    stdout_fl = open(redir_flnm, "w")
                except IsADirectoryError:
                    ugen.err_Q(
                        f"{err_msg_head}; is a directory: \"{redir_flnm}\" (pos {redir_param.start})"
                    )
                    return uerr.RC.IS_A_DIR
                except PermissionError:
                    ugen.err_Q(
                        f"{err_msg_head}; access denied: \"{redir_flnm}\""
                    )
                    return uerr.RC.PERM_DENIED
                except OSError as e:
                    # TODO: Change the error code later
                    ugen.err_Q(f"{err_msg_head}; OS error; {e.strerror}")
                    return uerr.RC.OS_ERR
                stdout_obj = stdout_fl
                skip += 1
                if cmd_src == "built-in":
                    sys.stdout = stdout_fl
            # Redirect STDERR
            elif is_redir_stderr:
                redir_flnm = cmd_expr.get_simp_cmd(i + 1).get_param(0)
                err_msg_head = "redirect STDERR failed"
                try:
                    stderr_fl = open(redir_flnm.val, "w")
                except IsADirectoryError:
                    ugen.err_Q(f"{err_msg_head}; is a directory: \"{redir_flnm}\"")
                    return uerr.RC.IS_A_DIR
                except PermissionError:
                    ugen.err_Q(
                        f"{err_msg_head}; access denied: \"{redir_flnm}\""
                    )
                    return uerr.RC.PERM_DENIED
                except OSError as e:
                    ugen.err_Q(
                        f"{err_msg_head}; OS error; {e.strerror}"
                    )
                    return uerr.RC.OS_ERR
                stderr_obj = stderr_fl
                skip += 1
                if cmd_src == "built-in":
                    sys.stderr = stderr_fl

            try:
                res = self.exec_cmd(
                    cmd_nm,
                    cmd_fn,
                    cmd_spec,
                    cmd_src,
                    params,
                    is_tty,
                    stdin,
                    stdout_obj,
                    stderr_obj,
                )
                err_code = err_code or res.err_code
            finally:
                # Undo changes made for built-in commands
                if cmd_src == "built-in":
                    if is_pipe or is_redir_stdout:
                        sys.stdout = old_stdout
                    elif is_redir_stderr:
                        sys.stderr = old_stderr

            stdin = ""
            if is_pipe:
                stdin = buf_stdout.getvalue()
                ugen.debug(
                    ugen.fmt_d_stmt(
                        "gen",
                        f"STDIN from '{cmd_nm}'",
                        f"{len(stdin)} chrs",
                    ),
                )

        # DEBUG: Expression execute time end
        ugen.debug_Q(
            ugen.fmt_d_stmt(
                "time",
                "expr_exec",
                self.fmt_t_ns(time.perf_counter_ns() - _t_exec_expr),
            ),
        )
        return err_code

    def exec_cmd_seq(self, cmd_seq: past.CmdSeq, cwd: str):
        err_code = uerr.RC.ALL_GOOD
        # DEBUG: Full sequence execute time start
        _t_full_seq = time.perf_counter_ns()

        ugen.debug_Q(ugen.fmt_d_stmt("gen", "exec seq", cmd_seq))

        idx = 0
        while idx < len(cmd_seq):
            cmd_expr = cmd_seq[idx]
            err_code_or_alias = self.exec_cmd_expr(cmd_expr, cwd, stdin="")
            # If that return value is a string, it means command was an alias,
            # and sequence needs to be edited
            if isinstance(err_code_or_alias, str):
                cmd_seq.pop(idx)
                cmd_seq[idx : idx] = self.parser.get_cmd_seq(
                    err_code_or_alias,
                    self.usr_dir,
                    cwd,
                    start=0,
                )
                continue
            err_code = err_code_or_alias
            idx += 1

        # DEBUG: Full sequence execute time end
        ugen.debug_Q(
            ugen.fmt_d_stmt(
                "time",
                "full_seq_exec",
                self.fmt_t_ns(time.perf_counter_ns() - _t_full_seq),
            ),
        )
        return err_code

    def syn_chk(self, cmd_expr: past.CmdExpr) -> int:
        num_ops = len(cmd_expr.ops)
        i = 0

        while i < num_ops:
            l_simp_cmd = cmd_expr.get_simp_cmd(i)
            r_simp_cmd = cmd_expr.get_simp_cmd(i + 1)
            op = cmd_expr.get_op(i)

            # No parameters on the right of operator
            if r_simp_cmd is None:
                ugen.err_Q(
                    f"Expected at least one parameter on the right of operator at pos {op.end}",
                )
                return uerr.RC.EXPD_PARAM_RT_OP
            if len(r_simp_cmd) < 1:
                ugen.err_Q(
                    f"Missing parameter for operator '{op}' at pos {op.end}",
                )
                return uerr.RC.EXPD_PARAM_RT_OP
            # Too many parameters on the right of STDOUT redirect operator
            if isinstance(op, past.RedirSTDOUT) and len(r_simp_cmd) > 1:
                ugen.err_Q(
                    f"Unexpected parameter for STDOUT redirection at pos {r_simp_cmd.params[1].start}",
                )
                return uerr.RC.UNEXPD_PARAM_STDOUT_REDIRN
            # Too many parameters on the right of STDERR redirect operator
            elif isinstance(op, past.RedirSTDERR) and len(r_simp_cmd) > 1:
                ugen.err_Q(
                    f"Unexpected parameter for STDERR redirection at pos {r_simp_cmd.params[1].start}",
                )
                return uerr.RC.UNEXPD_PARAM_STDOUT_REDIRN

            i += 1

        return uerr.RC.ALL_GOOD

    def rn_cmd_fn(self, cmd_fn: TH_CmdFn, data: ugen.CmdData) -> int:
        cmd_ret = uerr.RC.ALL_GOOD

        # DEBUG: Run command function time start
        _t_rn_cmd_fn = time.perf_counter_ns()

        try:
            cmd_ret = cmd_fn(data)
        except ugen.InvVarTypErr as e:
            cmd_ret = cmd_ret or uerr.RC.ENV_VAR_INV_TYP
            ugen.err_Q(
                f"var {e.var_nm}: expected {e.var_typ.__name__}', got '{e.got_typ.__name__}'",
            )
        except ugen.InvVarNmErr as e:
            cmd_ret = cmd_ret or uerr.RC.ENV_VAR_INV_NM
            ugen.err_Q(f"Invalid variable name: '{e.var_nm}'")
        except ugen.UnkVarErr as e:
            cmd_ret = cmd_ret or uerr.RC.ENV_UNK_VAR
            ugen.err_Q(f"Unknown variable: '{e.var_nm}'")

        # DEBUG: Run command function time end
        ugen.debug_Q(ugen.fmt_d_stmt(
            "time",
            "rn_cmd_fn",
            self.fmt_t_ns(time.perf_counter_ns() - _t_rn_cmd_fn),
        ))
        return cmd_ret

    def exec(self, ln: str, cwd: str):
        tmp = self.parser.get_cmd_seq(ln, self.usr_dir, cwd, start=0)
        if isinstance(tmp, int):
            return tmp
        return self.exec_cmd_seq(tmp, cwd)
