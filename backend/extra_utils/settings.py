"""The texts and pictures that belong to the whole website; used by the form and by editing on the page."""
from config import MEDIA_DIR
from extra_utils.site_pages import rename_owner
from models import Setting, db

TEXTS = ["title", "name", "tagline", "info_note", "keywords", "photo", "banner", "github_user"]
REQUIRED = {"title", "name", "photo", "banner", "github_user"}
DEFAULTS = {"banner": "images/galaxies_comic.png", "github_user": "SutirthaMukherjee2004", "own_photos": ["images/Profile.jpeg"],
            "top_repos": ["Dark_Matter_Magnetized_Disc_Mirror_Axion_Dielectric_Haloscope_Experiment",
                          "Analysis-of-Neutrino-Oscillation-and-Axion-Photon-Resonant-Coupling-", "Cosmological_Simulations",
                          "Local-Dark-Matter-density-RC.", "Non_Thermal_Cooling_Synchtron_Spectral_Analysis",
                          "Modelling-Complex-System"]}


class SettingError(Exception):
    pass


def put(key, value):
    db.session.get(Setting, key).value = value


def editable():
    values = Setting.all()
    institute = values["institute"]
    return {**{key: values.get(key) or "" for key in TEXTS},
            "institute_name": institute["name"], "institute_href": institute["href"], "own_photos": own_photos(),
            "top_repos": values["top_repos"]}


def change(values):
    """Write the given values; the others stay as they are."""
    values = {key: value.strip() if isinstance(value, str) else value for key, value in values.items()}
    old = editable()
    unknown = [key for key in values if key not in old]
    if unknown:
        raise SettingError(f"Unknown setting: {unknown[0]}")
    for key in REQUIRED & set(values):
        if not values[key]:
            raise SettingError(f"{key.replace('_', ' ').capitalize()} cannot be empty")
    for key in ("photo", "banner"):
        if key in values and not is_picture(values[key]):
            raise SettingError(f"There is no picture {values[key]}")
    if values.get("institute_href") and not values["institute_href"].startswith(("https://", "http://")):
        raise SettingError("The address of the institute starts with https://")
    for key in TEXTS:
        if key in values:
            put(key, values[key])
    if values.get("title", old["title"]) != old["title"]:
        rename_owner(old["title"], values["title"])
    put("institute", {"name": values.get("institute_name", old["institute_name"]),
                      "href": values.get("institute_href", old["institute_href"])})
    if "own_photos" in values:
        photos = lines(values["own_photos"])
        wrong = [name for name in photos if not is_picture(name)]
        if wrong:
            raise SettingError(f"There is no picture {wrong[0]}")
        put("own_photos", photos)
    if "top_repos" in values:  # a pasted address is fine too
        put("top_repos", [line.rstrip("/").split("/")[-1] for line in lines(values["top_repos"])])


def lines(value):
    found = value.splitlines() if isinstance(value, str) else value
    return [line.strip() for line in found if line.strip()]


def is_picture(name):
    path = (MEDIA_DIR / name).resolve()
    return path.is_relative_to(MEDIA_DIR) and path.is_file()


def own_photos():
    """The only pictures search engines may show: photos of the owner."""
    values = Setting.all()
    return list(dict.fromkeys([values["photo"], *values["own_photos"]]))
