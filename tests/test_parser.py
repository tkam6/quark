import os
import unittest

from src.parser import ast_nodes as past
from src.parser import eng as peng
from src.utils import err_codes as uerr
from tests import common as tcom


class ParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = peng.Parser()

    def parse(self, txt: str) -> None:
        with tcom.capture_stderr() as stderr:
            res = self.parser.get_cmd_seq(
                txt,
                usr_dir=os.path.join(os.sep, "tmp"),
                pth=os.path.join(os.sep, "tmp"),
            )
        return res

    def test_empty_inp(self) -> None:
        res = self.parse("")
        self.assertIsInstance(res, past.CmdSeq)
        self.assertEqual(len(res), 1)
        self.assertEqual(len(res[0].simp_cmds[0]), 0)

    def test_simp_cmd(self) -> None:
        res = self.parse("echo hello")
        self.assertIsInstance(res, past.CmdSeq)
        command = res[0].simp_cmds[0]
        self.assertEqual([param.val for param in command.params], [
            "echo",
            "hello",
        ])

    def test_pipe(self) -> None:
        res = self.parse("echo hello | cat")
        expression = res[0]
        self.assertEqual(len(expression.simp_cmds), 2)
        self.assertIsInstance(expression.ops[0], past.Pipe)

    def test_quoted_arg(self) -> None:
        res = self.parse("echo \"hello world\"")
        command = res[0].simp_cmds[0]
        self.assertEqual(command.params[1].val, "hello world")

    def test_unclosed_quote(self) -> None:
        res = self.parse("echo \"hello")
        self.assertEqual(res, uerr.RC.NO_CLOSING_QUOTE)

    def test_syn_no_first_simp_cmd(self) -> None:
        res = self.parse("| echo")
        self.assertIsInstance(res, int)
        self.assertEqual(res, uerr.RC.EXPD_SIMP_CMD)

    def test_syn_no_last_simp_cmd(self):
        res = self.parse("echo |")
        self.assertIsInstance(res, int)
        self.assertEqual(res, uerr.RC.EXPD_SIMP_CMD)

    def test_syn_no_intermediate_simp_cmd(self):
        res = self.parse("echo | | ls")
        self.assertIsInstance(res, int)
        self.assertEqual(res, uerr.RC.EXPD_SIMP_CMD)

    def test_syn_no_intermediate_last_simp_cmd(self):
        res = self.parse("echo | &")
        self.assertIsInstance(res, int)
        self.assertEqual(res, uerr.RC.EXPD_SIMP_CMD)


if __name__ == "__main__":
    unittest.main()
