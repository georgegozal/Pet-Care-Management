from odoo.http import request, route

from odoo.addons.portal.controllers import portal


class CustomerPortal(portal.CustomerPortal):
    def _get_portal_pets(self):
        """The pets of the logged-in owner, without the archived ones.

        The record rule limits owners to their own pets. Staff see all pets, but
        in the app: these pages are only for owners.
        """
        pets = request.env["animal"].with_context(bin_size=True)
        return pets.search([]) if request.env.user._is_portal() else pets

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "pet_count" in counters:
            values["pet_count"] = len(self._get_portal_pets())
        return values

    @route("/my/pets", type="http", auth="user", website=True)
    def portal_my_pets(self, **kwargs):
        values = self._prepare_portal_layout_values()
        values.update({"page_name": "pets", "pets": self._get_portal_pets()})
        return request.render("pet_care_portal.portal_my_pets", values)

    @route("/my/pets/<int:pet_id>", type="http", auth="user", website=True)
    def portal_my_pet(self, pet_id, **kwargs):
        # Not in sudo, so that the page cannot show what the owner may not read.
        pet = self._get_portal_pets().filtered(lambda pet: pet.id == pet_id)
        if not pet:
            return request.redirect("/my/pets")
        values = self._prepare_portal_layout_values()
        values.update({"page_name": "pet", "pet": pet})
        return request.render("pet_care_portal.portal_my_pet", values)
