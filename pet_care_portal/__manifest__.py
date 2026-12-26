{
    "name": "Pet Care Management - Owner Portal",
    "summary": "Pet owners see their pets, appointments and invoices online",
    "version": "18.0.1.0.0",
    "category": "Pet Care Management",
    "author": "Giorgi Gozalishvili",
    "website": "https://github.com/georgegozal/Pet-Care-Management",
    "license": "AGPL-3",
    "depends": [
        "pet_care_management",
        "portal",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/portal_access.xml",
        "data/ir_config_parameter_data.xml",
        "data/mail_template_data.xml",
        "views/portal_templates.xml",
        "views/online_appointment_templates.xml",
        "views/online_change_templates.xml",
        "views/res_config_settings_views.xml",
        "views/resource_booking_type_views.xml",
        "views/resource_booking_views.xml",
    ],
    "demo": [
        "demo/portal_demo.xml",
    ],
    "assets": {
        "web.assets_tests": [
            "pet_care_portal/static/tests/tours/**/*",
        ],
    },
}
