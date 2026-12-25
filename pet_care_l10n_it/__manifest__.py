{
    "name": "Pet Care Management - Italy",
    "summary": "Italian VAT, ENPAV and separate veterinary invoices for a pet care business",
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
        "security/res_groups.xml",
        "data/ir_exports_data.xml",
        "views/account_move_views.xml",
        "views/product_template_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "demo": [
        "demo/company_demo.xml",
        "demo/invoice_demo.xml",
    ],
    "post_init_hook": "_post_init",
}
