"""Readable captions for research figures, derived from their file names."""
import re

# (pattern, replacement, replace every match)
_LABEL_RULES = [
    (r"^(data|rc|surface-current|surface|joint-likelihood)[-_]", r"", False),
    (r"^fig[-_ ]?[0-9]+[a-z]?\b[-_]?", r"", False),
    (r"^current[-_]?fig[0-9]+[a-z]?\b[-_]?", r"", False),
    (r"^plot[-_ ]?[0-9]+[a-z]?\b[-_]?", r"", False),
    (r"\bfig[-_ ]?[0-9]+[a-z]?\b[-_]?", r"", True),
    (r"[-_]+", r" ", True),
    (r"^madmax\s+", r"", False),
    (r"\bbn06\b", r"BN06", True),
    (r"\bqiid\b", r"QIID", True),
    (r"\bpvalues\b", r"p values", True),
    (r"\brhodm\b", r"rho DM", True),
    (r"\brs\b", r"scale radius", True),
    (r"\bvdf\b", r"velocity distribution", True),
    (r"\bshm\b", r"standard halo model", True),
    (r"\blsr\b", r"LSR", True),
    (r"\bruwe\b", r"RUWE", True),
    (r"\brv\b", r"radial velocity", True),
    (r"\bgc\b", r"globular cluster", True),
    (r"\boc\b", r"open cluster", True),
    (r"\bkg\b", r"KG", True),
    (r"\bmgfe\b", r"Mg Fe", True),
    (r"\bfeh\b", r"Fe H", True),
    (r"\balphafe\b", r"alpha Fe", True),
    (r"\balpham\b", r"alpha M", True),
    (r"\bsigmaz\b", r"sigma Z", True),
    (r"\bsigma\b", r"sigma", True),
    (r"\s+", r" ", True),
    (r"^([1-4])$", r"run panel \1", False),
]

# First keyword match wins.
_SENTENCES = [
    (r"kernel|frequency",
     "Kernel response and frequency-domain structure for the MADMAX signal model"),
    (r"qiid|p values",
     "Per-step QIID p-value behaviour across repeated MADMAX search runs"),
    (r"run panel 1",
     "MADMAX run diagnostic for the first simulated search configuration"),
    (r"run panel 2",
     "MADMAX run diagnostic for the second simulated search configuration"),
    (r"run panel 3",
     "MADMAX run diagnostic for the third simulated search configuration"),
    (r"run panel 4",
     "MADMAX run diagnostic for the fourth simulated search configuration"),
    (r"sky grid",
     "Sky-footprint grid used to organize the stellar catalogue"),
    (r"extinction",
     "Extinction correction diagnostic across the compiled stellar sample"),
    (r"hr diagram",
     "Hertzsprung-Russell structure of the selected catalogue sources"),
    (r"keil",
     "Kiel-diagram view of the stellar-parameter selection"),
    (r"relative distance error",
     "Relative-distance uncertainty behaviour for the catalogue calibration"),
    (r"distance comparison",
     "Cross-survey comparison of distance estimates and calibration residuals"),
    (r"gmag",
     "G-band magnitude distribution for the assembled stellar sample"),
    (r"fe h|metallicity|mh",
     "Metallicity-space diagnostic for the selected tracer population"),
    (r"radial velocity|drv",
     "Radial-velocity calibration and survey-to-survey consistency diagnostic"),
    (r"globular cluster|ngc|draco|sgr",
     "Validation against known halo tracers, clusters, or satellite systems"),
    (r"purity|completeness",
     "Purity and completeness diagnostic for the catalogue-selection method"),
    (r"radial dist",
     "Radial-distribution comparison for the selected tracer sample"),
    (r"ruwe",
     "RUWE quality-control diagnostic for the astrometric selection"),
    (r"zslice|thin disc|second moments|velocity ellipsoid|dispersion",
     "Stellar-kinematic moment diagnostic used in the rotation-curve analysis"),
    (r"crossterm|jeans|density|selection|systematic",
     "Systematic-control diagnostic for the Jeans and rotation-curve reconstruction"),
    (r"outer halo|beta|anisotropy",
     "Outer-halo anisotropy and rotation-curve comparison diagnostic"),
    (r"rho dm|scale radius|standard halo model|velocity distribution|rotation curve prior|mcmc",
     "Joint-likelihood dark-matter constraint and local phase-space diagnostic"),
    (r"alpha|mg fe|population counts|chemical",
     "Chemical-abundance selection diagnostic for separating Milky Way tracer populations"),
    (r"sigma|surface density|kg integral|hsigma|sech",
     "Surface-density and vertical-force diagnostic from stellar-kinematic modelling"),
]


def _figure_label(src):
    label = re.sub(r"\.[a-z0-9]+$", "", src.rsplit("/", 1)[-1], flags=re.I)
    for pattern, replacement, every in _LABEL_RULES:
        label = re.sub(pattern, replacement, label, count=0 if every else 1, flags=re.I)
    return label.strip() or "research figure"


def _sentence(label):
    lower = label.lower()
    for pattern, sentence in _SENTENCES:
        if re.search(pattern, lower):
            return sentence
    label = re.sub(r"\bvs\b", "versus", label, flags=re.I)
    label = re.sub(r"\bmcmc\b", "MCMC", label, flags=re.I)
    return label[:1].upper() + label[1:]


def figure_caption(topic_title, src):
    return f"{topic_title}: {_sentence(_figure_label(src))}."
