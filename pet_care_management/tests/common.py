from odoo.tests import TransactionCase, new_test_user
from odoo.tools.misc import file_open
from odoo.tools.translate import (
    TranslationFileReader,
    TranslationModuleReader,
    get_po_paths,
)

# The same in Italian.
SAME_IN_ITALIAN = {"ENPAV", "ID", "No", "kg"}


def is_demo_wanted(env):
    """Whether this database was made with demo data.

    Asks Odoo's own module: ours says no when its demo data failed to install.
    """
    return env.ref("base.module_base").demo


def activate_italian(env):
    """Add Italian the way the setup guide says, unless it was there already."""
    if "it_IT" in dict(env["res.lang"].get_installed()):
        return
    env["base.language.install"].create(
        {"lang_ids": [(6, 0, env.ref("base.lang_it").ids)]}
    ).lang_install()


def use_english(env):
    """Let everyone read English, which most tests expect.

    Odoo gives everyone the language that the database was made with.
    """
    env["res.lang"]._activate_lang("en_US")
    env["ir.default"].set("res.partner", "lang", "en_US")
    env["res.partner"].with_context(active_test=False).search([]).lang = "en_US"


def untranslated(env, module):
    """The texts of the module that a user does not see in our Italian.

    Either they have no translation, or the one of another module replaces it.
    What our files leave empty, such as "Sales Order", is up to Odoo.
    """
    ours = {}
    for path in get_po_paths(module, "it_IT"):
        with file_open(path, "rb") as po:
            for row in TranslationFileReader(po):
                ours[row["src"]] = row["value"]

    def is_ours(source, value):
        if not ours.get(source):
            return bool(value)
        # Odoo gives no value for a name that is the same in Italian.
        return (value or source) == ours[source]

    return {
        (source, value)
        for _module, _type, _name, _id, source, value, _comments in (
            TranslationModuleReader(env.cr, modules=[module], lang="it_IT")
        )
        if source not in SAME_IN_ITALIAN and not is_ours(source, value)
    }


class PetCareCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        use_english(cls.env)
        cls.doctor = cls._new_staff("doctor")
        cls.groomer = cls._new_staff("groomer")
        cls.receptionist = cls._new_staff("receptionist")
        cls.manager = cls._new_staff("manager")
        cls.staff = cls.doctor | cls.groomer | cls.receptionist | cls.manager
        cls.no_role = new_test_user(
            cls.env, login="no_role", groups="base.group_user"
        )
        cls.owner = cls.env["res.partner"].create({"name": "Pet Owner"})
        cls.dog = cls.env.ref("animal.dog")
        cls.beagle = cls.env.ref("animal.beagle")
        cls.rabies = cls.env["pet.vaccination.type"].create({"name": "Rabies"})

    @classmethod
    def _new_staff(cls, role):
        # Only the role is given: it must bring all other access by itself.
        return new_test_user(
            cls.env, login=role, groups=f"pet_care_management.group_{role}"
        )

    @classmethod
    def _set_up_accounting(cls):
        if not cls.env.company.chart_template:
            cls.env["account.chart.template"].try_loading(
                "generic_coa", company=cls.env.company, install_demo=False
            )

    @classmethod
    def _pet_values(cls, **values):
        return {
            "name": "Rex",
            "owner_id": cls.owner.id,
            "species_id": cls.dog.id,
            "breed_id": cls.beagle.id,
            **values,
        }

    @classmethod
    def _vaccination_values(cls, pet, **values):
        return {
            "pet_id": pet.id,
            "type_id": cls.rabies.id,
            "date": "2025-01-15",
            "doctor_id": cls.doctor.id,
            **values,
        }


class AppointmentCase(PetCareCase):
    """A clinic with one doctor and one groomer, open 08:00-17:00 UTC on weekdays."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner.email = "owner@example.com"
        cls.pet = cls.env["animal"].create(cls._pet_values())
        cls.working_hours = cls.env["resource.calendar"].create(
            {
                "name": "Opening hours",
                "tz": "UTC",
                "attendance_ids": [(5, 0, 0)]
                + [
                    (
                        0,
                        0,
                        {
                            "name": "Day",
                            "dayofweek": str(day),
                            "hour_from": 8,
                            "hour_to": 17,
                        },
                    )
                    for day in range(5)
                ],
            }
        )
        cls.doctor_combination = cls._new_combination(cls.doctor)
        cls.groomer_combination = cls._new_combination(cls.groomer)
        # Set up by the manager, as the setup guide says.
        cls.check_up = (
            cls.env["resource.booking.type"]
            .with_user(cls.manager)
            .create(
                {
                    "name": "Check-up",
                    "duration": 0.5,
                    "resource_calendar_id": cls.working_hours.id,
                    "combination_rel_ids": [
                        (0, 0, {"combination_id": combination.id})
                        for combination in cls.doctor_combination
                        | cls.groomer_combination
                    ],
                }
            )
        )

    @classmethod
    def _new_combination(cls, user):
        resource = cls.env["resource.resource"].create(
            {
                "name": user.name,
                "resource_type": "user",
                "user_id": user.id,
                "calendar_id": cls.working_hours.id,
                "tz": "UTC",
            }
        )
        return cls.env["resource.booking.combination"].create(
            {"resource_ids": [(6, 0, resource.ids)]}
        )

    @classmethod
    def _book(cls, user, combination=None, **values):
        """Book an appointment as this user, with the doctor by default."""
        if not values.get("combination_auto_assign"):
            combination = combination or cls.doctor_combination
            values |= {
                "combination_auto_assign": False,
                "combination_id": combination.id,
            }
        return (
            cls.env["resource.booking"]
            .with_user(user)
            .create(
                {
                    "pet_id": cls.pet.id,
                    "type_id": cls.check_up.id,
                    "start": "2030-01-08 09:00:00",
                    **values,
                }
            )
        )
