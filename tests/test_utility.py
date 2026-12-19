from phreeqpython.utility import convert_units

class TestUtility:

    def test_convert_units(self):
        # test unit conversions
        assert round(
            convert_units('NaOH', 1, from_units='mol', to_units='mmol'), 0
        ) == 1000.0
        assert round(
            convert_units('NaOH', 1, from_units='mol', to_units='mg'), 0
        ) == 39997.0

        assert round(
            convert_units('NaOH', 1, from_units='mmol', to_units='mol'), 4
        ) == 0.001
        assert round(
            convert_units('NaOH', 1, from_units='mmol', to_units='mg'), 3
        ) == 39.997
        assert round(
            convert_units('NaOH', 1, from_units='mmol', to_units='ug'), 0
        ) == 39997.0

        assert round(
            convert_units('NaOH', 1, from_units='mg', to_units='mmol'), 4
        ) == 0.025
        assert round(
            convert_units('NaOH', 1, from_units='mg', to_units='mol'), 7
        ) == 2.5e-05
        assert round(
            convert_units('NaOH', 1, from_units='mg', to_units='ug'), 0
        ) == 1000.0

        assert round(
            convert_units('NaOH', 1, from_units='ug', to_units='mmol'), 7
        ) == 2.5e-05
        assert round(
            convert_units('NaOH', 1, from_units='ug', to_units='mol'), 10
        ) == 2.5e-08
        assert round(
            convert_units('NaOH', 1, from_units='ug', to_units='mg'), 4
        ) == 0.001

    def test_convert_units_ionic_and_redox(self):
        import pytest

        assert convert_units('CO3-2', 1, 'mmol', 'mg') == pytest.approx(60.008, abs=1e-3)
        assert convert_units('HCO3-', 1, 'mmol', 'mg') == pytest.approx(61.016, abs=1e-3)
        assert convert_units('Ca+2', 1, 'mmol', 'mg') == pytest.approx(40.078, abs=1e-3)
        assert convert_units('NH4+', 1, 'mmol', 'mg') == pytest.approx(18.039, abs=1e-3)
        assert convert_units('SO4-2', 1, 'mmol', 'mg') == pytest.approx(96.056, abs=1e-3)
        assert convert_units('Fe+3', 1, 'mmol', 'mg') == pytest.approx(55.845, abs=1e-3)
        assert convert_units('C(4)', 1, 'mmol', 'mg') == pytest.approx(12.011, abs=1e-3)

        with pytest.raises(ValueError):
            convert_units('NaOH', 1, from_units='mol', to_units='ppm')
        with pytest.raises(ValueError):
            convert_units('NaOH', 1, from_units='ppm', to_units='mol')
