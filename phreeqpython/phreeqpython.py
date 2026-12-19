""" Phreeqpython module """

import os
import gzip
from pathlib import Path
from .viphreeqc import VIPhreeqc
from .solution import Solution
from .gas import Gas
from .equilibriumphase import EquilibriumPhase
from .utility import convert_units
import warnings

class PhreeqPython(object):
    """ PhreeqPython Class to interact with the VIPHREEQC module """

    def __init__(self, database=None, database_directory = None, from_file=None,
        debug=False):
        # Create VIPhreeqc Instance
        self.ip = VIPhreeqc()
        self.ip.debug = debug
        self.chain = False
        self.chain_buffer = ""
        # Load Vitens.dat database. The VIPhreeqc module is unable to handle relative paths
        if not database:
            database = "vitens.dat"

        if not database_directory:
            database_directory = Path(os.path.dirname(__file__) + "/database")

        database_path = database_directory / database
        if not database_directory.exists():
            raise FileNotFoundError("Database directory does not exist.")

        if not database_path.exists():
            raise FileNotFoundError("Database file not found")

        self.ip.load_database(database_path)


        self.buffer = False
        self.solution_counter = -1
        self.gas_counter = -1
        self.phase_counter = -1
        self.chain_solution_number = None

        if from_file:
            with gzip.open(from_file, "rb") as dump:
                inputstr = dump.read().decode('utf-8') + "\nEND\n"
                self.ip.run_string(inputstr)

                solutions = self.ip.get_solution_list()
                # force IPHREEQC to calculate all the solution properties
                for solution_number in solutions:
                    self.change_solution(solution_number, {'Na': 0})

                if solutions:
                    self.solution_counter = solutions[-1]
        
    def add_equilibrium_phase(self, components=None, to_si=None, amount=None):
        self.phase_counter += 1

        inputstr = "EQUILIBRIUM_PHASE {}\n".format(self.phase_counter)

        components = [] if components is None else (list(components) if isinstance(components, list) else [components])
        to_si = [] if to_si is None else (list(to_si) if isinstance(to_si, list) else [to_si])
        amount = [] if amount is None else (list(amount) if isinstance(amount, list) else [amount])

        if len(to_si) < len(components):
            to_si.extend([0 for _ in range(len(components) - len(to_si))])
        if len(amount) < len(components):
            amount.extend([10 for _ in range(len(components) - len(amount))])



        for num in range(len(components)):
            inputstr += "{} {} {}\n".format(components[num], to_si[num], amount[num])
        
        inputstr += "SAVE EQUILIBRIUM_PHASE {}\n".format(self.phase_counter)
        self.ip.run_string(inputstr)

        return EquilibriumPhase(self, self.phase_counter)


    def add_gas(self, components=None, pressure=1.0, volume=1.0, fixed_pressure=True, fixed_volume=False, equilibrate_with=False):
        """ add a gas phase to the VIPhreeqc stack """

        if fixed_pressure and fixed_volume:
            raise ValueError("Cannot create a gas with a fixed pressure and a fixed volume!")

        if equilibrate_with is not False and equilibrate_with is not None and not fixed_volume:
            raise ValueError("Only gas phases with a fixed_volume can be created in equilibrium with a solution")

        self.gas_counter += 1


        inputstr = "GAS_PHASE {}\n".format(self.gas_counter)
        if fixed_pressure:
            inputstr += "-fixed_pressure \n"
        if fixed_volume:
            inputstr += "-fixed_volume \n"

        inputstr += "-volume {}\n".format(volume)
        inputstr += "-pressure {}\n".format(pressure)

        for gas, comp_pressure in (components or {}).items():
            inputstr += "{} {} \n".format(gas, comp_pressure)

        if equilibrate_with is not False and equilibrate_with is not None:
            if isinstance(equilibrate_with, Solution):
                inputstr += "-equilibrate {}\n".format(equilibrate_with.number)
            else:
                inputstr += "-equilibrate {}\n".format(equilibrate_with)


        inputstr += "SAVE GAS_PHASE "+str(self.gas_counter) + "\n"
        inputstr += "END \n"

        self.ip.run_string(inputstr)

        return Gas(self, self.gas_counter)

    def add_solution_raw(self, composition=None):
        warnings.warn("add_solution_raw is deprecated, use add_solution and add_solution_simple instead", DeprecationWarning)
        return self.add_solution(composition)

    def add_solution(self, composition=None, extraneous=None):
        """ add a solution to the VIPhreeqc Stack, allowing more control over the
        created solution """

        self.solution_counter += 1
        inputstr = "SOLUTION "+str(self.solution_counter) + "\n"
        if len(composition) > 0:
            for key, value in composition.items():
                inputstr += "  "+key+" "+str(value) + "\n"

        if not self.chain:
            inputstr += "SAVE SOLUTION "+str(self.solution_counter) + "\n"
            inputstr += "END \n"
            self.ip.run_string(inputstr)
        else:
            self.chain_buffer += inputstr

        return Solution(self, self.solution_counter, extraneous=extraneous)

    def add_solution_simple(self, composition=None, temperature=25, units='mmol'):
        """ add a solution to the VIPhreeqc Stack and add all individual components
        in a reaction step
        """
        self.solution_counter += 1

        inputstr = "SOLUTION "+str(self.solution_counter) + "\n"
        inputstr += "-temp "+str(temperature) + "\n"
        if len(composition) > 0:
            inputstr += "REACTION 1 \n"
            for species, amount in composition.items():
                moles = convert_units(species, amount, units, 'mmol')
                inputstr += species + " " + str(moles) + "\n"
            inputstr += "1 mmol \n"

        if not self.chain:
            inputstr += "SAVE SOLUTION "+str(self.solution_counter) + "\n"
            inputstr += "END \n"
            self.ip.run_string(inputstr)
        else:
            self.chain_buffer += inputstr


        return Solution(self, self.solution_counter)

    def add_master_species(self, element, master_species, alkalinity=0, gfw=1, egfw=""):
        """ add a master species to the VIPhreeqc Instance """
        inputstr = "SOLUTION_MASTER_SPECIES; {} {} {} {} {} \n".format(element, master_species, alkalinity, gfw, egfw)
        self.buffer = inputstr

    def add_species(self, reaction, log_k=0, delta_h=0, egfw=None):
        """ add a solution species to the VIPhreeqc Instance """
        inputstr = self.buffer if self.buffer else ""
        self.buffer = False
        inputstr +=  "SOLUTION_SPECIES \n {} \n".format(reaction)
        inputstr += "log_k {}".format(log_k)

        self.ip.run_string(inputstr)

    def change_solution(self, solution_number, elements, create_new=False):
        """ change solution composition by adding/removing elements """

        inputstr = ""

        if not self.chain:
            inputstr += "USE SOLUTION "+str(solution_number)+"\n"

        inputstr += "REACTION 1 \n"
        for element, change in elements.items():
            inputstr += element + " " + str(change) + "\n"
        inputstr += "1 mol \n"
        if create_new:
            self.solution_counter += 1
            solution_number = self.solution_counter
            if self.chain:
                self.chain_solution_number = solution_number

        if not self.chain:
            inputstr += "SAVE SOLUTION "+str(solution_number) + "\n"
            inputstr += "END"
            self.ip.run_string(inputstr)
        else:
            self.chain_buffer += inputstr

        return Solution(self, solution_number)

    def equalize_solution(self, solution_number, phases, to_si, in_phase=None, with_element=None):
        """ saturate or desaturate (equalize) a solution with one or more phases """

        phases = list(phases) if isinstance(phases, list) else [phases]
        to_si = list(to_si) if isinstance(to_si, list) else [to_si]
        if in_phase is None:
            in_phase = [10]
        else:
            in_phase = list(in_phase) if isinstance(in_phase, list) else [in_phase]
        if with_element is None:
            with_element = [None]
        else:
            with_element = list(with_element) if isinstance(with_element, list) else [with_element]

        # fill default inputs for shorter lists
        if len(to_si) < len(phases):
            to_si.extend([0 for _ in range(len(phases) - len(to_si))])

        if len(in_phase) < len(phases):
            in_phase.extend([10 for _ in range(len(phases) - len(in_phase))])

        if len(with_element) < len(phases):
            with_element.extend([None for _ in range(len(phases) - len(with_element))])

        inputstr = ""

        if not self.chain:
            inputstr += "USE SOLUTION "+str(solution_number)+"\n"

        inputstr += "EQUILIBRIUM PHASES 1 \n"

        for num in range(len(phases)):

            if with_element[num]:
                inputstr += phases[num] + " " + str(to_si[num]) + " " + with_element[num] + " " + str(in_phase[num]) + "\n"
            else:
                inputstr += phases[num] + " " + str(to_si[num]) + " " + str(in_phase[num]) + "\n"

        if not self.chain:
            inputstr += "SAVE SOLUTION "+str(solution_number) + "\n"
            inputstr += "END"
            self.ip.run_string(inputstr)
        else:
            self.chain_buffer += inputstr

        return Solution(self, solution_number)

    def mix_solutions(self, solutions):
        """ Create a mixture from two other solutions """
        # set of phreeqpython IDs
        pp_ids = set()
        extraneous = {}
        fractions_by_number = {}

        def merge_extraneous(n, extraneous, fraction):
            for k, v in n.items():
                if isinstance(v, dict):
                    extraneous[k] = {} if k not in extraneous else extraneous[k]
                    merge_extraneous(v, extraneous[k], fraction)
                else:
                    extraneous[k] = extraneous.get(k, 0) + v * fraction

        for solution, fraction in solutions.items():
            if isinstance(solution, Solution):
                pp_ids.add(solution.pp.ip.id_)
                merge_extraneous(solution.extraneous, extraneous, fraction)
                number = solution.number
            else:
                number = solution
            fractions_by_number[number] = fractions_by_number.get(number, 0) + fraction

        if len(pp_ids) > 1:
            raise ValueError('Cannot Mix solutions belonging to seperate PhreeqPython instances!')

        new_number = self.solution_counter + 1
        # mix two or more solutions to obtain a new solution
        inputstr = "MIX 1 \n"
        for number, fraction in fractions_by_number.items():
            inputstr += str(number) + " " + str(fraction) + "\n"
        inputstr += "SAVE SOLUTION " + str(new_number) + "\n"
        inputstr += "END \n"

        self.ip.run_string(inputstr)
        self.solution_counter = new_number

        return Solution(self, self.solution_counter, extraneous=extraneous)

    def interact_solution_gas(self, solution_number, gas_number):
        """ Interact solution with gas phase """
        inputstr = "USE SOLUTION " + str(solution_number) + "\n"
        inputstr += "USE GAS_PHASE " + str(gas_number) + "\n"
        inputstr += "SAVE GAS_PHASE " + str(gas_number) + "\n"
        inputstr += "SAVE SOLUTION " + str(solution_number) + "\n"
        inputstr += "END"
        self.ip.run_string(inputstr)

    def interact_solution_phase(self, solution_number, phase_number):
        """ Interact solution with equilibrium phase """
        inputstr = "USE SOLUTION " + str(solution_number) + "\n"
        inputstr += "USE EQUILIBRIUM_PHASE " + str(phase_number) + "\n"
        inputstr += "SAVE EQUILIBRIUM_PHASE " + str(phase_number) + "\n"
        inputstr += "SAVE SOLUTION " + str(solution_number) + "\n"
        inputstr += "END"
        self.ip.run_string(inputstr)


    def change_solution_temperature(self, solution_number, temperature):
        """ change temperature """
        inputstr = "USE SOLUTION " + str(solution_number) + "\n"
        inputstr += "REACTION_TEMPERATURE 1 \n"
        inputstr += str(temperature) + "\n"
        inputstr += "SAVE SOLUTION " + str(solution_number) + "\n"
        inputstr += "END\n"

        self.ip.run_string(inputstr)
        return Solution(self, solution_number)

    def copy_solution(self, solution_number):
        """ Copy a solution to create a new one """
        # add a solution to the VIPhreeqc Stack
        self.solution_counter += 1
        # mix two or more solutions to obtain a new solution
        inputstr = "COPY SOLUTION " + str(solution_number) + " " + str(self.solution_counter) + "\n"
        inputstr += "END\n"

        self.ip.run_string(inputstr)

        return Solution(self, self.solution_counter)

    def copy_gas(self, gas_number):
        """ Copy a solution to create a new one """
        # add a solution to the VIPhreeqc Stack
        self.gas_counter += 1
        # mix two or more solutions to obtain a new solution
        inputstr = "COPY GAS_PHASE " + str(gas_number) + " " + str(self.gas_counter) + "\n"
        inputstr += "END\n"

        self.ip.run_string(inputstr)

        return Gas(self, self.gas_counter)

    def empty_solution(self):
        return self.add_solution({})

    def remove_solutions(self, solution_number_list):
        """ Remove solutions from VIPhreeqc memory """
        inputstr = "DELETE \n"
        inputstr += "-solution " + ' '.join(map(str, solution_number_list))
        self.ip.run_string(inputstr)

    def remove_gases(self, gas_number_list):
        """ Remove solutions from VIPhreeqc memory """
        inputstr = "DELETE \n"
        inputstr += "-gas_phase " + ' '.join(map(str, gas_number_list))
        self.ip.run_string(inputstr)

    def get_solution(self, number):
        return Solution(self, number)

    def dump_solutions(self, solution_number_list = None, filename='dump.gz'):
        """ Dump solutions to raw file for transmission to another VIPhreeqc instance """
        if not solution_number_list:
            solution_number_list = []

        inputstr = "DUMP \n"
        inputstr += "-solution " + ' '.join(map(str, solution_number_list)) + "\n"
        inputstr += "END\n"

        self.ip.set_dump_string_on()
        try:
            self.ip.run_string(inputstr)
            dump = self.ip.get_dump_string()
        finally:
            self.ip.set_dump_string_off()

        # write to file
        with gzip.open(filename, 'wb') as dumpfile:
            dumpfile.write(dump)
    
    def start_chain(self, number):
        self.chain = True
        self.chain_solution_number = number
        self.chain_buffer = "USE SOLUTION " + str(number) + "\n"

    def end(self):
        if not self.chain or self.chain_solution_number is None:
            raise RuntimeError("No active chain to end.")
        target = self.chain_solution_number
        buf = self.chain_buffer
        self.chain = False
        self.chain_solution_number = None
        self.chain_buffer = ""
        inputstr = "SAVE SOLUTION " + str(target) + "\n"
        inputstr += "END \n"
        self.ip.run_string(buf + inputstr)


    def get_solution_list(self):
        return self.ip.get_solution_list()

