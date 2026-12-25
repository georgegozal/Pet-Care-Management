from odoo import _, models
from odoo.exceptions import UserError

from .account_chart_template import ENPAV_TYPE


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _create_invoices(self, grouped=False, final=False, date=None):
        self._use_current_enpav()
        return super()._create_invoices(grouped=grouped, final=final, date=date)

    def _use_current_enpav(self):
        """An invoice needs the ENPAV of the day it is made, not of the order.

        ENPAV and VAT are included in the price, so the owner pays the same.
        """
        for order in self:
            # Sudo: whoever sells may have no access to the main company.
            company = order.company_id.sudo().root_id
            current = order.fiscal_position_id.map_tax(company.l10n_it_enpav_tax_id)
            if not current:
                continue
            for line in order.order_line:
                enpav = line.tax_id.filtered(
                    lambda tax: tax.l10n_it_pension_fund_type == ENPAV_TYPE
                )
                # What was invoiced, or paid in advance, is taken back as it was.
                if (
                    enpav
                    and enpav != current
                    and not line.is_downpayment
                    and line.qty_to_invoice > 0
                ):
                    line.with_context(use_current_enpav=True).tax_id = (
                        line.tax_id - enpav + current
                    )

    def _create_account_invoices(self, invoice_vals_list, final):
        """Bill veterinary services to private owners on their own invoice."""
        separate = []
        for vals in invoice_vals_list:
            separate += self._separate_veterinary(vals)
        return super()._create_account_invoices(separate, final)

    def _separate_veterinary(self, invoice_vals):
        company = self.env["res.company"].browse(invoice_vals["company_id"])
        owner = self.env["res.partner"].browse(invoice_vals["partner_id"])
        if not company._bills_as_private_owner(owner):
            return [invoice_vals]
        lines = {True: [], False: []}
        section, sections_added = None, set()
        # Notes go with the service above them in their section, or the next one.
        notes = []
        current = last = None
        for command in invoice_vals["invoice_line_ids"]:
            line = command[2]
            if line["display_type"] == "line_section":
                section, sections_added = command, set()
                current = None
            elif line["display_type"] == "line_note":
                (notes if current is None else lines[current]).append(command)
            else:
                current = last = self._is_veterinary_invoice_line(line)
                if section and current not in sections_added:
                    lines[current].append(section)
                    sections_added.add(current)
                lines[current] += [*notes, command]
                notes = []
        if notes and last is not None:
            lines[last] += [section, *notes] if section else notes
        if not (lines[True] and lines[False]):
            return [invoice_vals]
        return [{**invoice_vals, "invoice_line_ids": lines[kind]} for kind in lines]

    def _is_veterinary_invoice_line(self, line_vals):
        product = self.env["product.product"].browse(line_vals.get("product_id") or [])
        # Always one command that sets them all.
        taxes = self.env["account.tax"].browse(
            [tax for command in line_vals["tax_ids"] for tax in command[2]]
        )
        return product._is_billed_as_veterinary(taxes)

    def _check_enpav_for_down_payment(self):
        """A down payment has no service: only ENPAV tells what it is for."""
        for order in self:
            missing = order.order_line.filtered(
                lambda line: line.product_id.is_veterinary
                and not line.product_id.browse()._is_billed_as_veterinary(line.tax_id)
            )
            if missing:
                raise UserError(
                    _(
                        "These veterinary services have no ENPAV on the order, so a "
                        "down payment for them could go to SdI by mistake. Delete "
                        "their lines and add them again first:\n\n- %s",
                        "\n- ".join(missing.product_id.mapped("display_name")),
                    )
                )

    def _get_veterinary_shares(self):
        """What the owner pays for veterinary services and for the rest."""
        self.ensure_one()
        shares = {True: 0, False: 0}
        for line in self.order_line:
            if not line.display_type and not line.is_downpayment:
                veterinary = line.product_id._is_billed_as_veterinary(line.tax_id)
                shares[veterinary] += line.price_total
        return shares


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _get_protected_fields(self):
        # A locked order must still be invoiced with the current ENPAV.
        fields = super()._get_protected_fields()
        if self.env.context.get("use_current_enpav"):
            return [name for name in fields if name != "tax_id"]
        return fields
