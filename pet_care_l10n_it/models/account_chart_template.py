from odoo import Command, models
from odoo.addons.account.models.chart_template import template

# Odoo's VAT taxes for sales, by their name in the Italian accounting data.
SALES_VAT = ("22v", "10v", "5v", "4v")
# Odoo's pension fund type for ENPAV.
ENPAV_TYPE = "TC11"


def enpav_rate_values(rate):
    """What differs between ENPAV taxes with different rates."""
    return {
        "name": f"{rate:g}% ENPAV",
        "invoice_label": f"{rate:g}% Contributo ENPAV",
        "amount": rate,
    }


class AccountChartTemplate(models.AbstractModel):
    _inherit = "account.chart.template"

    @template("it", "account.tax")
    def _get_it_pet_care_account_tax(self):
        repartition = [
            Command.create(
                {"document_type": document, "repartition_type": kind, **values}
            )
            for document in ("invoice", "refund")
            for kind, values in (("base", {}), ("tax", {"account_id": "2630"}))
        ]
        return {
            # Prices are what the owner pays. Only for these taxes: the setting of
            # the company would also change how vendor bills are entered.
            **{name: {"price_include_override": "tax_included"} for name in SALES_VAT},
            # Like the pension fund taxes that come with Odoo. The rate is the one
            # from 1 January 2027. It becomes 4% in 2030.
            "enpav_v": {
                **enpav_rate_values(3.0),
                "amount_type": "percent",
                "type_tax_use": "sale",
                "sequence": 5,
                "tax_group_id": "tax_group_pension_fund",
                "l10n_it_pension_fund_type": ENPAV_TYPE,
                "price_include_override": "tax_included",
                "include_base_amount": True,
                "repartition_line_ids": repartition,
            },
        }

    @template("it", "res.company")
    def _get_it_pet_care_res_company(self):
        return {self.env.company.id: {"l10n_it_enpav_tax_id": "enpav_v"}}

    def _load(self, template_code, company, install_demo, force_create=True):
        was_italian = company._is_italian_main_company()
        res = super()._load(template_code, company, install_demo, force_create)
        if not was_italian and company._is_italian_main_company():
            company._add_missing_vat_to_pet_services()
        return res
