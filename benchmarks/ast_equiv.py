"""Check that two versions of Python files are the same program apart from type annotations and
`typing` imports: parse both, strip annotations, drop `from typing import ...`, compare the trees.
python benchmarks/ast_equiv.py OLD_REF [paths...]   (compares git OLD_REF:path with the working file)"""
import ast, subprocess, sys

class Strip(ast.NodeTransformer):
    def visit_arg(self, n):
        n.annotation = None; return self.generic_visit(n)
    def visit_FunctionDef(self, n):
        n.returns = None; return self.generic_visit(n)
    visit_AsyncFunctionDef = visit_FunctionDef
    def visit_AnnAssign(self, n):
        self.generic_visit(n)
        if n.value is None:
            return ast.Pass()
        return ast.copy_location(ast.Assign(targets=[n.target], value=n.value, type_comment=None), n)
    def visit_ImportFrom(self, n):
        return None if n.module == "typing" else n

def norm(src):
    t = Strip().visit(ast.parse(src))
    return ast.dump(ast.fix_missing_locations(t), include_attributes=False)

def main(ref, paths):
    bad = []
    for p in paths:
        old = subprocess.run(["git", "show", f"{ref}:{p}"], capture_output=True, text=True).stdout
        new = open(p).read()
        if norm(old) != norm(new):
            bad.append(p)
    print("files compared:", len(paths), "| NOT equivalent:", bad if bad else "none")
    return 1 if bad else 0

if __name__ == "__main__":
    ref = sys.argv[1]
    paths = sys.argv[2:] or subprocess.run(["git", "diff", "--name-only", ref, "--", "*.py"], capture_output=True, text=True).stdout.split()
    sys.exit(main(ref, paths))
