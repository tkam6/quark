import unittest

from src.parser import ast_nodes as ast
from src.parser.eng import Parser
from src.utils import err_codes


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = Parser()

    def parse(self, text):
        return self.parser.get_cmd_seq(
            text,
            usr_dir="/home/test-user",
            pth="/tmp",
        )

    def test_empty_input(self):
        result = self.parse("")
        self.assertIsInstance(result, ast.CmdSeq)
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0].simp_cmds[0]), 0)

    def test_simple_command(self):
        result = self.parse("echo hello")
        self.assertIsInstance(result, ast.CmdSeq)
        command = result[0].simp_cmds[0]
        self.assertEqual([param.val for param in command.params], [
            "echo",
            "hello",
        ])

    def test_pipe(self):
        result = self.parse("echo hello | cat")
        expression = result[0]
        self.assertEqual(len(expression.simp_cmds), 2)
        self.assertIsInstance(expression.ops[0], ast.Pipe)

    def test_quoted_argument(self):
        result = self.parse('echo "hello world"')
        command = result[0].simp_cmds[0]
        self.assertEqual(command.params[1].val, "hello world")

    def test_unclosed_quote(self):
        result = self.parse('echo "hello')
        self.assertEqual(result, err_codes.RC.NO_CLOSING_QUOTE)


if __name__ == "__main__":
    unittest.main()
