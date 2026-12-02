"""唯一数据源：首页清单、技能包里的标准、脚本、criteria.json 和教材，都必须与仓库根目录一致。"""
import os, subprocess, sys, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

class Sync(unittest.TestCase):
    def test_everything_is_generated_from_one_source(self):
        p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "render_standard.py"), "--check"], capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        self.assertEqual(p.returncode, 0, p.stdout.decode("utf-8", "replace"))

if __name__ == "__main__":
    unittest.main()
