"""Self-test of comment_only_check.strip_comments: a comment change passes, a code change does not, and comment markers
inside string, character and raw-string literals are kept as code. Run from this folder or with it on the path.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comment_only_check import strip_comments, tokens  # noqa: E402

A = ('int x = 1; // c\n'
     'const char* u = "http://a/*b*/"; /* blk\n */ char q = \'\\\'\'; auto r = R"d(//x)d";\n')
B = ('int x = 1; // a longer comment\n'
     '// a new line of comment\n'
     'const char* u = "http://a/*b*/";   char q = \'\\\'\'; auto r = R"d(//x)d";\n')
C = B.replace("x = 1", "x = 2")
D = B.replace('"http://a/*b*/"', '"http://a/*c*/"')

print("comment change passes:", tokens(strip_comments(A)) == tokens(strip_comments(B)))
print("code change caught:", tokens(strip_comments(A)) != tokens(strip_comments(C)))
print("string change caught:", tokens(strip_comments(A)) != tokens(strip_comments(D)))
print("tokens:", tokens(strip_comments(A)))
