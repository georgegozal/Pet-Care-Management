from . import models, wizard


def _post_init(env):
    for name in ("examination", "vaccination"):
        service = env.ref(
            f"pet_care_management.service_{name}", raise_if_not_found=False
        )
        if service:
            service.is_veterinary = True
    # Companies that got the Italian accounting data before this module. The one in
    # the demo data got it with this module, so it already has our taxes.
    companies = env["res.company"].search([])
    for company in companies.filtered(
        lambda c: c._is_italian_main_company() and not c.l10n_it_enpav_tax_id
    ):
        charts = env["account.chart.template"].with_company(company)
        charts._load_data(
            {
                "account.tax": {
                    name: values
                    for name, values in charts._get_it_pet_care_account_tax().items()
                    # A VAT tax that was deleted does not come back.
                    if name == "enpav_v" or charts.ref(name, raise_if_not_found=False)
                },
                "res.company": charts._get_it_pet_care_res_company(),
            }
        )
        company._add_missing_vat_to_pet_services()
