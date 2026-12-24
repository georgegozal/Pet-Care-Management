{
    "name": "Pet Care Management",
    "summary": "Pets, appointments and billing for a pet care business",
    "version": "18.0.1.0.0",
    "category": "Pet Care Management",
    "author": "Giorgi Gozalishvili",
    "website": "https://github.com/georgegozal/Pet-Care-Management",
    "license": "AGPL-3",
    "depends": [
        "animal",
        "resource_booking",
        "sale_resource_booking",
    ],
    "data": [
        "security/res_groups.xml",
        "security/animal_access.xml",
        "security/ir.model.access.csv",
        "views/animal_views.xml",
        "views/animal_menus.xml",
        "views/pet_vaccination_views.xml",
        "views/res_partner_views.xml",
    ],
    "application": True,
}
