from odoo.tests import TransactionCase, new_test_user


class PetCareCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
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
