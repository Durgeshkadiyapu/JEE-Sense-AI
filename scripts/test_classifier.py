import asyncio
import asyncpg
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

# Signature mappings for Mathematics (Subject ID: 1)
MATH_SIGNATURES = {
    1: ['set', 'subset', 'union', 'intersection', 'relation', 'equivalence', 'one-one', 'onto', 'composite function', 'domain', 'range of function'],
    2: ['complex number', 'modulus', 'argand', 'quadratic equation', 'roots of', 'discriminant', 'imaginary', 'i = sqrt', 'z1', 'z2'],
    3: ['matrix', 'matrices', 'determinant', 'adjoint', 'inverse of matrix', 'eigen', 'rank of', 'singular matrix', 'symmetric matrix', 'skew-symmetric'],
    4: ['permutation', 'combination', 'npr', 'ncr', 'arrangements', 'selection of', 'factorial'],
    5: ['binomial theorem', 'binomial coefficient', 'expansion of', 'general term', 'middle term', 'remainder when'],
    6: ['sequence', 'series', 'a.p.', 'g.p.', 'h.p.', 'arithmetic progression', 'geometric progression', 'common difference', 'common ratio', 'sum to n terms', 'sum of infinite'],
    7: ['limit', 'continuity', 'continuous', 'differentiable', 'derivative', 'dy/dx', 'mean value theorem', 'rolle', 'tangent and normal', 'maxima', 'minima', 'increasing function', 'decreasing function'],
    8: ['integral', 'integration', 'antiderivative', 'definite integral', 'area under curve', 'area bounded by', 'dx', 'indefinite integral'],
    9: ['differential equation', 'order of differential', 'degree of differential', 'integrating factor', 'dy/dx +', 'homogeneous differential'],
    10: ['straight line', 'slope', 'circle', 'parabola', 'ellipse', 'hyperbola', 'eccentricity', 'foci', 'latus rectum', 'tangent to circle', 'conic section'],
    11: ['three dimensional', '3d geometry', 'direction cosine', 'direction ratios', 'plane equation', 'line in space', 'shortest distance between', 'coplanar'],
    12: ['vector', 'dot product', 'cross product', 'scalar triple product', 'unit vector', 'projection of vector', 'coplanar vectors', 'a x b', 'a . b'],
    13: ['probability', 'bayes', 'conditional probability', 'random variable', 'mean and variance', 'variance', 'standard deviation', 'binomial distribution'],
    14: ['trigonometric', 'sin', 'cos', 'tan', 'trigonometry', 'height and distance', 'general solution of']
}

# Signature mappings for Physics (Subject ID: 2)
PHYSICS_SIGNATURES = {
    15: ['dimensions of', 'dimensional analysis', 'significant figures', 'least count', 'vernier', 'screw gauge', 'error in measurement'],
    16: ['kinematics', 'velocity-time', 'speed', 'acceleration', 'projectile motion', 'relative velocity', 'displacement', 'horizontal range'],
    17: ['newton', 'laws of motion', 'force', 'friction', 'pulley', 'momentum', 'impulse', 'normal reaction', 'pseudo force'],
    18: ['work done', 'kinetic energy', 'potential energy', 'power', 'conservation of energy', 'conservative force', 'collision', 'elastic collision'],
    19: ['rotational', 'moment of inertia', 'torque', 'angular momentum', 'radius of gyration', 'rolling motion', 'center of mass'],
    20: ['gravitation', 'gravitational potential', 'escape velocity', 'orbital velocity', 'satellite', 'kepler', 'acceleration due to gravity', 'g ='],
    21: ['young modulus', 'stress and strain', 'hooke', 'viscosity', 'terminal velocity', 'bernoulli', 'surface tension', 'capillary', 'fluid pressure'],
    22: ['thermodynamics', 'carnot', 'isothermal', 'adiabatic', 'entropy', 'first law of thermodynamics', 'heat engine', 'efficiency of engine'],
    23: ['kinetic theory', 'rms speed', 'ideal gas', 'mean free path', 'degree of freedom', 'molar heat capacity', 'specific heat ratio', 'gamma'],
    24: ['simple harmonic motion', 'shm', 'oscillation', 'pendulum', 'wave equation', 'doppler effect', 'sound wave', 'transverse wave', 'beats'],
    25: ['electrostatic', 'coulomb', 'electric field', 'electric potential', 'gauss law', 'electric flux', 'capacitor', 'dielectric', 'capacitance'],
    26: ['current electricity', 'drift velocity', 'ohm', 'resistance', 'kirchhoff', 'wheatstone', 'potentiometer', 'meter bridge', 'heating effect'],
    27: ['magnetic field', 'biot-savart', 'ampere law', 'lorentz force', 'galvanometer', 'cyclotron', 'solenoid', 'magnetic dipole', 'hysteresis'],
    28: ['electromagnetic induction', 'faraday law', 'lenz law', 'self induction', 'mutual induction', 'alternating current', 'ac circuit', 'lcr circuit', 'resonance frequency', 'transformer'],
    29: ['electromagnetic wave', 'displacement current', 'poynting vector', 'speed of light', 'em spectrum'],
    30: ['ray optics', 'wave optics', 'mirror', 'lens', 'refraction', 'snell', 'prism', 'interference', 'young double slit', 'ydse', 'diffraction', 'polarization'],
    31: ['dual nature', 'photoelectric effect', 'work function', 'stopping potential', 'de-broglie', 'photon'],
    32: ['bohr model', 'hydrogen atom', 'energy level', 'rydberg', 'atomic spectra', 'nucleus', 'radioactive', 'half-life', 'binding energy', 'mass defect'],
    33: ['semiconductor', 'p-n junction', 'diode', 'zener diode', 'logic gate', 'truth table', 'transistor', 'photodiode', 'led'],
    34: ['experimental skills', 'metre bridge', 'vernier calliper', 'galvanometer into ammeter', 'focal length of convex lens']
}

# Signature mappings for Chemistry (Subject ID: 3)
CHEMISTRY_SIGNATURES = {
    35: ['mole concept', 'molar mass', 'empirical formula', 'stoichiometry', 'limiting reagent', 'normality', 'molarity'],
    36: ['bohr radius', 'quantum number', 'de broglie', 'heisenberg uncertainty', 'aufbau', 'hund rule', 'electronic configuration'],
    37: ['chemical bonding', 'vsepr', 'hybridisation', 'hybridization', 'dipole moment', 'molecular orbital', 'mot', 'bond order', 'hydrogen bond'],
    38: ['enthalpy', 'entropy', 'gibbs free energy', 'spontaneous', 'hess law', 'first law', 'calorimetry', 'delta h', 'delta g'],
    39: ['solution', 'raoult law', 'colligative property', 'osmotic pressure', 'elevation in boiling', 'depression in freezing', 'van t hoff factor'],
    40: ['equilibrium constant', 'le chatelier', 'ph of', 'buffer solution', 'solubility product', 'ksp', 'acid dissociation', 'ka', 'kb'],
    41: ['redox', 'oxidation state', 'electrochemical cell', 'nernst equation', 'galvanic cell', 'emf of cell', 'faraday law of electrolysis', 'kohlrausch'],
    42: ['chemical kinetics', 'rate of reaction', 'order of reaction', 'first order', 'half life', 'arrhenius equation', 'activation energy'],
    43: ['periodic table', 'ionization enthalpy', 'electron gain enthalpy', 'electronegativity', 'atomic radii'],
    44: ['p-block', 'boron', 'carbon family', 'nitrogen', 'phosphorus', 'oxygen', 'halogen', 'noble gas', 'interhalogen'],
    45: ['d-block', 'f-block', 'transition element', 'lanthanoid', 'actinoid', 'magnetic moment', 'color of ion', 'lanthanoid contraction'],
    46: ['coordination compound', 'ligand', 'iupac name of complex', 'crystal field theory', 'cft', 'isomers in coordination', 'chelating'],
    47: ['purification', 'chromatography', 'detection of nitrogen', 'estimation of carbon', 'carius method', 'kjeldahl method'],
    48: ['organic chemistry', 'iupac nomenclature', 'inductive effect', 'resonance', 'hyperconjugation', 'carbocation', 'electrophile', 'nucleophile'],
    49: ['alkane', 'alkene', 'alkyne', 'aromatic', 'benzene', 'ozonolysis', 'markovnikov', 'friedel-crafts'],
    50: ['haloalkane', 'haloarene', 'sn1', 'sn2', 'elimination reaction', 'nucleophilic substitution', 'grignard'],
    51: ['alcohol', 'phenol', 'ether', 'aldehyde', 'ketone', 'carboxylic acid', 'cannizzaro', 'aldol condensation', 'esterification'],
    52: ['amine', 'diazonium salt', 'aniline', 'hoffmann', 'carbylamine test', 'basic character of amines'],
    53: ['biomolecule', 'carbohydrate', 'glucose', 'amino acid', 'protein', 'peptide bond', 'nucleic acid', 'dna', 'rna', 'vitamin'],
    54: ['practical chemistry', 'qualitative analysis', 'salt analysis', 'flame test', 'group reagent']
}

print("Signatures configured for all 54 official units!")
