import unittest
from check_release_config import checks
class ConfigTests(unittest.TestCase):
    def test_local_default_only(self):
        env={"LAB_MODE":"local","LAB_API_TOKEN":"ccm-lab-local-demo","LAB_OPERATOR_TOKEN":"ccm-lab-operator-demo","LAB_APPROVER_TOKEN":"ccm-lab-approver-demo"}
        self.assertTrue(all(ok for ok,_ in checks(env)))
        self.assertFalse(all(ok for ok,_ in checks(env,True)))
    def test_local_strong(self):
        env=dict(LAB_MODE="local",LAB_API_TOKEN="a"*32,LAB_OPERATOR_TOKEN="b"*32,LAB_APPROVER_TOKEN="c"*32)
        self.assertTrue(all(ok for ok,_ in checks(env,True)))
    def test_remote(self):
        env=dict(LAB_MODE="remote",DB_USER="ccm_remote",DB_PASSWORD="p"*32,LAB_REMOTE_TOKEN="r"*32)
        self.assertTrue(all(ok for ok,_ in checks(env)))
        for delta in [{"DB_USER":"ccm_lab"},{"LAB_REMOTE_TOKEN":"short"},{"DB_PASSWORD":"r"*32},{"LAB_OPERATOR_TOKEN":"should-not-be-here"}]:
            self.assertFalse(all(ok for ok,_ in checks(env|delta)))
if __name__=="__main__":unittest.main(verbosity=2)
