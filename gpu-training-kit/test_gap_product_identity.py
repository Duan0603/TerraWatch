import unittest
from audit_gap_product_identity import parse_header,classify


class GapProductIdentityTests(unittest.TestCase):
    def test_version_token_does_not_mean_final(self):
        h=parse_header(b'DOI=10.5067/GPM/IMERG/3B-HH-L/07;\nFileName=example.V07C.RT-H5;\n')
        self.assertEqual(classify(h),'IMERG_LATE')
        self.assertEqual(h['FileName'],'example.V07C.RT-H5')

    def test_three_dois_and_unknown_are_distinguished(self):
        for token,expected in [('3B-HH-E','IMERG_EARLY'),('3B-HH-L','IMERG_LATE'),('3B-HH','IMERG_FINAL')]:
            self.assertEqual(classify({'DOI':f'10.5067/GPM/IMERG/{token}/07'}),expected)
        self.assertEqual(classify({'FileName':'example.V07C.HDF5'}),'UNKNOWN')


if __name__=='__main__':unittest.main()
