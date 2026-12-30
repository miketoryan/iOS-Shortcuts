import unittest
import copy
from build import *

class Tests(unittest.TestCase):
    def test_public(self):
        s=public_sample()
        x=build(s)
        validate(x,s)
        self.assertEqual([a[ID] for a in x[KEY]], [VPN, DELAY, RUN, DELAY, VPN, NOTICE])
        for i in [0,4]:
            self.assertEqual(set(x[KEY][i][P]['WFVPN']), {'title'})
    def test_private_preserved(self):
        s=public_sample()
        s[KEY][0][P]['WFVPN']['identifier']='synthetic-fixture'
        self.assertEqual(build(s)[KEY][0],s[KEY][0])
    def test_missing(self):
        s=public_sample()
        s[KEY].pop()
        with self.assertRaises(ValueError): build(s)
    def test_duplicate(self):
        s=public_sample()
        s[KEY].append(copy.deepcopy(s[KEY][0]))
        with self.assertRaises(ValueError): build(s)
    def test_empty_helper(self):
        with self.assertRaises(ValueError): build(public_sample(),'')
if __name__=='__main__': unittest.main()
