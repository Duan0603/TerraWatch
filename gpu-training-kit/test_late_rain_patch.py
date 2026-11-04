import unittest

import numpy as np

from build_late_rain_patch import valid_domain


class DomainTests(unittest.TestCase):
    def test_nan_and_nodata_mixture_does_not_become_valid(self):
        data = np.array([[[np.nan, 0., -9999.]], [[-9999., np.nan, np.nan]]])
        np.testing.assert_array_equal(valid_domain(data, -9999.), [[False, True, False]])

    def test_zero_rain_is_valid_and_infinity_is_not(self):
        data = np.array([[[0., np.inf, np.nan]], [[2., -np.inf, np.nan]]])
        np.testing.assert_array_equal(valid_domain(data, -9999.), [[True, False, False]])


if __name__ == '__main__':
    unittest.main()
