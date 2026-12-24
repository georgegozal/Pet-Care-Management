{
    "name": "Pet Care Management - Italy",
    "summary": "Italian VAT and ENPAV for a pet care business",
    "version": "18.0.1.0.0",
    "category": "Pet Care Management",
    "author": "Giorgi Gozalishvili",
    "website": "https://github.com/georgegozal/Pet-Care-Management",
    "license": "AGPL-3",
    "depends": [
        "l10n_it_edi_withholding",
        "pet_care_management",
    ],
    "data": [
        "views/product_template_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "post_init_hook": "_post_init",
}
