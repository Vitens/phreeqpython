import gzip
import inspect
import pytest

from phreeqpython import PhreeqPython
from phreeqpython.utility import convert_units


class TestCoreFixes:

    def test_total_elements_no_cross_element_inflation(self):
        pp = PhreeqPython()
        sol = pp.add_solution_simple({
            'CaCl2': 1.0,
            'Na2CO3': 1.0,
            'NaNO3': 1.0,
            'BaCl2': 0.5,
            'FeCl2': 0.5,
            'NaF': 0.5,
            'SiO2': 0.5,
            'PbCl2': 0.1,
            'NaH2PO4': 0.2,
        })

        assert sol.total('C') == pytest.approx(1.0, abs=1e-6)
        assert sol.total('Ca') == pytest.approx(1.0, abs=1e-6)
        assert sol.total('Cl') == pytest.approx(4.2, abs=1e-6)
        assert sol.total('N') == pytest.approx(1.0, abs=1e-6)
        assert sol.total('Na') == pytest.approx(3.7, abs=1e-6)
        assert sol.total('B') == pytest.approx(0.0, abs=1e-9)
        assert sol.total('Ba') == pytest.approx(0.5, abs=1e-6)
        assert sol.total('S') == pytest.approx(0.0, abs=1e-9)
        assert sol.total('Si') == pytest.approx(0.5, abs=1e-6)
        assert sol.total('F') == pytest.approx(0.5, abs=1e-6)
        assert sol.total('Fe') == pytest.approx(0.5, abs=1e-6)
        assert sol.total('P') == pytest.approx(0.2, abs=1e-6)
        assert sol.total('Pb') == pytest.approx(0.1, abs=1e-6)

        # Carbonic mass balance: CO2 + HCO3 + CO3 == total('C')
        assert sol.total('CO2') + sol.total('HCO3') + sol.total('CO3') == pytest.approx(1.0, abs=1e-6)

        # Pb(CO3)2-2 must be counted with stoichiometry 2 in total('CO3')
        pb_dicarb = sol.species_moles.get('Pb(CO3)2-2', 0.0) * 1e3
        assert pb_dicarb > 0
        expected_co3 = sum(
            val * (2 if 'Pb(CO3)2' in name else 1)
            for name, val in sol.species_moles.items()
            if 'CO3' in name and 'HCO3' not in name
        ) * 1e3
        assert sol.total('CO3') == pytest.approx(expected_co3, abs=1e-9)

        # Exact charged species and mg conversions
        assert sol.total('HCO3-') == pytest.approx(sol.species_moles['HCO3-'] * 1e3, abs=1e-9)
        assert sol.total('HCO3-', 'mg') == pytest.approx(
            convert_units('HCO3-', sol.species_moles['HCO3-'], 'mol', 'mg'), rel=1e-9
        )
        assert sol.total('Ca+2') == pytest.approx(sol.species_moles['Ca+2'] * 1e3, abs=1e-9)
        assert sol.total('C(4)', 'mg') == pytest.approx(12.011, abs=1e-2)

        # Hydrogen and oxygen totals reflect full water stoichiometry (~1 kg H2O)
        assert sol.total('H', 'mol') == pytest.approx(111.02, abs=0.05)
        assert sol.total('O', 'mol') == pytest.approx(55.52, abs=0.05)

        # remove_fraction remains consistent for both elements and H2O
        sol_h2o = pp.add_solution_simple({'NaCl': 1.0})
        orig_h2o = sol_h2o.total('H2O')
        sol_h2o.remove_fraction('H2O', 0.5)
        assert sol_h2o.total('H2O') == pytest.approx(orig_h2o * 0.5, rel=1e-3)

    def test_total_redox_and_polyatomic_species(self):
        pp = PhreeqPython()
        sr = pp.add_solution({
            'pH': 7, 'pe': 4,
            'C(4)': 1.0, 'C(-4)': 0.5,
            'N(5)': 0.3, 'N(-3)': 0.7,
            'Fe(2)': 0.4, 'Fe(3)': 0.1,
            'S(6)': 0.6, 'S(-2)': 0.2,
        })
        assert sr.total('C') == pytest.approx(1.5, abs=1e-6)
        assert sr.total('C(4)') == pytest.approx(1.0, abs=1e-6)
        assert sr.total('C(-4)') == pytest.approx(0.5, abs=1e-6)
        assert sr.total('N') == pytest.approx(1.0, abs=1e-6)
        assert sr.total('N(5)') == pytest.approx(0.3, abs=1e-6)
        assert sr.total('N(-3)') == pytest.approx(0.7, abs=1e-6)
        assert sr.total('Fe') == pytest.approx(0.5, abs=1e-6)
        assert sr.total('Fe(2)') == pytest.approx(0.4, abs=1e-6)
        assert sr.total('Fe(3)') == pytest.approx(0.1, abs=1e-6)
        assert sr.total('S') == pytest.approx(0.8, abs=1e-6)
        assert sr.total('S(6)') == pytest.approx(0.6, abs=1e-6)
        assert sr.total('S(-2)') == pytest.approx(0.2, abs=1e-6)

        # Seawater SO4 must include KSO4-
        sea = pp.add_solution({
            'units': 'ppm', 'pH': 8.22, 'temp': 25.0,
            'Ca': 412.3, 'Mg': 1291.8, 'Na': 10768.0, 'K': 399.1,
            'Cl': 19353.0, 'Alkalinity': '141.682 as HCO3', 'S(6)': 2712.0,
        })
        assert sea.total('SO4') + sea.total('HSO4') == pytest.approx(sea.total('S(6)'), abs=1e-6)
        assert sea.total('CO2') + sea.total('HCO3') + sea.total('CO3') == pytest.approx(sea.total('C'), abs=1e-6)

        # Acidic sulfate splits cleanly between SO4 and HSO4
        acid = pp.add_solution({'pH': 1.5, 'S(6)': 1.0})
        assert acid.total('SO4') + acid.total('HSO4') == pytest.approx(1.0, abs=1e-6)
        assert acid.total('HSO4') > acid.total('SO4')

        # O2 must not pick up CO2 / NO2-
        gas = pp.add_gas({'O2(g)': 0.2, 'CO2(g)': 0.01}, fixed_pressure=False, fixed_volume=True)
        water = pp.add_solution({})
        water.interact(gas)
        assert water.total('O2') == pytest.approx(water.species_moles['O2'] * 1e3, abs=1e-9)

        # Deleted solution returns -999.0 across branches
        deleted = pp.add_solution_simple({'NaCl': 1.0})
        deleted.forget()
        for key in ('Na', 'C(4)', 'H', 'O', 'HCO3-', 'CO3'):
            assert deleted.total(key) == pytest.approx(-999.0, abs=1e-9)

    def test_total_boron_in_phreeqc_dat(self):
        pp = PhreeqPython(database='phreeqc.dat')
        sol = pp.add_solution_simple({'BaCl2': 0.5, 'H3BO3': 0.3, 'Na2SO4': 0.5, 'SiO2': 0.5})
        assert sol.total('B') == pytest.approx(0.3, abs=1e-6)
        assert sol.total('Ba') == pytest.approx(0.5, abs=1e-6)
        assert sol.total('S') == pytest.approx(0.5, abs=1e-6)
        assert sol.total('Si') == pytest.approx(0.5, abs=1e-6)

    def test_change_solution_temperature_and_chain_end(self):
        pp = PhreeqPython()
        s0 = pp.add_solution_simple({'NaCl': 1.0})
        s1 = pp.add_solution_simple({'NaCl': 2.0})

        ret = pp.change_solution_temperature(s0.number, 50.0)
        assert ret.number == s0.number
        assert s0.temperature == pytest.approx(50.0, abs=1e-9)
        assert s1.temperature == pytest.approx(25.0, abs=1e-9)

        pp.start_chain(s0.number)
        pp.change_solution(s0.number, {'K': 0.001})
        pp.end()
        assert s0.total('K') == pytest.approx(1.0, abs=1e-6)
        assert s1.total('K') == pytest.approx(0.0, abs=1e-6)

        with pytest.raises(RuntimeError):
            pp.end()

    def test_arithmetic_no_mutation_and_self_addition(self):
        pp = PhreeqPython()
        a = pp.add_solution_simple({'NaCl': 1.0})
        a.extraneous = {'tag': 10.0}
        b = pp.add_solution_simple({'NaCl': 2.0})

        scaled = a * 0.2
        assert a.factor == 1
        assert scaled.factor == pytest.approx(0.2)

        with pytest.raises(TypeError, match="multiplication"):
            _ = a * "invalid"
        with pytest.raises(TypeError, match="division"):
            _ = a / "invalid"
        with pytest.raises(TypeError):
            _ = a * True
        with pytest.raises(TypeError):
            _ = scaled + 1
        assert a.factor == 1

        same_weighted = a * 0.2 + a * 0.8
        assert same_weighted.mass == pytest.approx(1.0, abs=1e-3)
        assert same_weighted.total('Na') == pytest.approx(1.0, abs=1e-4)
        assert same_weighted.extraneous['tag'] == pytest.approx(10.0, abs=1e-9)

        doubled = a + a
        assert doubled.mass == pytest.approx(2.0, abs=1e-3)
        assert doubled.total('Na') == pytest.approx(2.0, abs=1e-4)

        left_scaled = 0.25 * a + 0.75 * b
        assert left_scaled.total('Na') == pytest.approx(1.75, abs=1e-3)
        assert a.factor == 1
        assert b.factor == 1

        # Cross-instance addition raises without advancing counter
        pp2 = PhreeqPython()
        foreign = pp2.add_solution_simple({'NaCl': 1.0})
        counter_before = pp.solution_counter
        with pytest.raises(ValueError):
            _ = a + foreign
        assert pp.solution_counter == counter_before

    def test_mix_solutions_int_ids_and_counter_safety(self):
        pp = PhreeqPython()
        s0 = pp.add_solution_simple({'NaCl': 1.0})
        s1 = pp.add_solution_simple({'NaCl': 3.0})
        mixed = pp.mix_solutions({s0.number: 0.5, s1.number: 0.5})
        assert mixed.total('Na') == pytest.approx(2.0, abs=1e-4)

        pp2 = PhreeqPython()
        foreign = pp2.add_solution_simple({'NaCl': 1.0})
        counter_before = pp.solution_counter
        with pytest.raises(ValueError):
            pp.mix_solutions({s0: 0.5, foreign: 0.5})
        assert pp.solution_counter == counter_before

        # Duplicate solution references in dict (Solution + int) sum fractions
        dup_mixed = pp.mix_solutions({s0: 0.2, s0.number: 0.8})
        assert dup_mixed.mass == pytest.approx(1.0, abs=1e-3)
        assert dup_mixed.total('Na') == pytest.approx(1.0, abs=1e-4)

    def test_gas_dry_fractions_and_empty_gas(self):
        pp = PhreeqPython()
        gas = pp.add_gas(
            {'N2(g)': 0.78, 'O2(g)': 0.21, 'CO2(g)': 0.0004, 'H2O(g)': 0.03},
            pressure=1.0,
            volume=1.0,
            fixed_pressure=True,
        )
        dry = gas.dry_fractions
        assert 'H2O(g)' not in dry
        assert sum(dry.values()) == pytest.approx(1.0, abs=1e-12)
        assert dry['N2(g)'] == pytest.approx(0.78 / (0.78 + 0.21 + 0.0004), rel=1e-3)

        only_h2o = pp.add_gas({'H2O(g)': 0.03}, pressure=1.0, volume=1.0, fixed_pressure=True)
        assert only_h2o.dry_fractions == {}

        empty_gas = pp.add_gas({}, fixed_pressure=False, fixed_volume=True)
        assert empty_gas.components == {}
        assert empty_gas.fractions == {}
        assert empty_gas.partial_pressures == {}
        assert empty_gas.dry_fractions == {}

    def test_add_gas_equilibrate_with_solution_zero(self):
        pp = PhreeqPython()
        sol0 = pp.add_solution_simple({'NaCl': 1.0})
        assert sol0.number == 0
        gas = pp.add_gas(
            {'O2(g)': 0.0, 'H2O(g)': 0.0},
            volume=1.0,
            fixed_pressure=False,
            fixed_volume=True,
            equilibrate_with=0,
        )
        assert gas.components.get('H2O(g)', 0.0) > 0.0

    def test_saturate_respects_to_si(self):
        pp = PhreeqPython()
        sol = pp.add_solution_simple({'CaCl2': 1.0, 'Na2CO3': 1.0})
        assert sol.si('Calcite') > 1.0
        sol.saturate('Calcite', to_si=2.0)
        assert sol.si('Calcite') == pytest.approx(2.0, abs=1e-6)
        # Should not desaturate below current SI
        sol.saturate('Calcite', to_si=0.5)
        assert sol.si('Calcite') == pytest.approx(2.0, abs=1e-6)

    def test_equalize_and_equilibrium_phase_defaults_and_scalar_with_element(self):
        pp = PhreeqPython()
        sol = pp.add_solution({'Ca': 1.0, 'C': 2.0, 'pH': 8.0})
        sol.equalize(['Calcite', 'CO2(g)'], [0.0, -3.5], [10.0], 'HCl')
        assert sol.si('Calcite') == pytest.approx(0.0, abs=1e-6)
        assert sol.si('CO2(g)') == pytest.approx(-3.5, abs=1e-6)

        sig_eq = inspect.signature(sol.equalize)
        assert sig_eq.parameters['to_si'].default is None
        assert sig_eq.parameters['in_phase'].default is None
        assert sig_eq.parameters['with_chemical'].default is None

        sig_ep = inspect.signature(pp.add_equilibrium_phase)
        assert sig_ep.parameters['components'].default is None
        assert sig_ep.parameters['to_si'].default is None
        assert sig_ep.parameters['amount'].default is None

    def test_viphreeqc_mappings_and_guards(self):
        pp = PhreeqPython()
        assert pp.ip._add_error is not pp.ip._add_warning
        assert pp.ip._add_error is pp.ip.dll.AddError
        assert pp.ip._add_warning is pp.ip.dll.AddWarning
        pp.ip.add_warning("test warning")
        pp.ip.add_error("test error")

        with pytest.raises(NotImplementedError):
            pp.ip.get_thickness(0)

        deleted = pp.add_solution_simple({'NaCl': 1.0})
        num = deleted.number
        deleted.forget()
        assert pp.ip.get_species_masters(num) == {}

        # Empty-string splitting returns [] instead of ['']
        orig_get_phases = pp.ip.dll.GetPhases
        class _FakePhases:
            @staticmethod
            def GetPhases(_id, _sol):
                return b""
        pp.ip._get_species = lambda _id, _sol: b""
        pp.ip._get_elements = lambda _id, _sol: b""
        pp.ip._get_equilibrium_phase_components = lambda _id, _phase: b""
        assert pp.ip.get_species(0) == []
        assert pp.ip.get_elements(0) == []
        assert pp.ip.get_equilibrium_phase_components(0) == []
        orig_dll = pp.ip.dll
        pp.ip.dll = _FakePhases()
        try:
            assert pp.ip.get_phases(0) == []
        finally:
            pp.ip.dll = orig_dll
        assert orig_get_phases is not None

        # get_selected_output_value error branch uses raise_ipq_error (not missing raise_error)
        def _fake_get_value(_id, _row, _col, var):
            var.type = 1
            var.value.error_code = -2
            return 0
        pp.ip._get_value = _fake_get_value
        with pytest.raises(Exception, match="bad value"):
            pp.ip.get_selected_output_value(0, 0)

    def test_ionic_strength_docstrings(self):
        pp = PhreeqPython()
        assert 'mol/kgw' in type(pp.add_solution_simple({})).I.fget.__doc__
        assert 'mol/kgw' in type(pp.add_solution_simple({})).mu.fget.__doc__

    def test_dump_and_from_file_roundtrip_and_empty(self, tmp_path):
        pp = PhreeqPython()
        sol = pp.add_solution_simple({'CaCl2': 1.0, 'Na2CO3': 1.0})
        dump_path = tmp_path / "roundtrip.gz"
        pp.dump_solutions([sol.number], filename=str(dump_path))

        # Verify file is valid gzip (not left plaintext)
        with gzip.open(dump_path, 'rb') as fh:
            data = fh.read()
        assert b'SOLUTION_RAW' in data

        pp_loaded = PhreeqPython(from_file=str(dump_path))
        assert pp_loaded.buffer is False
        assert pp_loaded.gas_counter == -1
        assert pp_loaded.phase_counter == -1
        assert pp_loaded.solution_counter == sol.number
        loaded_sol = pp_loaded.get_solution(sol.number)
        assert loaded_sol.sc == pytest.approx(sol.sc, rel=1e-9)

        empty_path = tmp_path / "empty.gz"
        with gzip.open(empty_path, 'wb') as fh:
            fh.write(b'')
        pp_empty = PhreeqPython(from_file=str(empty_path))
        assert pp_empty.buffer is False
        assert pp_empty.solution_counter == -1
        assert pp_empty.gas_counter == -1
        assert pp_empty.phase_counter == -1
