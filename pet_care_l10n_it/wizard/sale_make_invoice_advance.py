from odoo import models


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"

    def _create_invoices(self, sale_orders):
        """Also separate a down payment, in proportion to what it is for.

        Odoo makes one invoice at a time, so let it make one for the veterinary
        services and one for the rest. Each time it only gets the lines of that
        share, and its part of a fixed amount: Odoo then corrects the cents.
        """
        order = self.sale_order_ids
        if self.advance_payment_method != "delivered":
            order._use_current_enpav()
        if (
            self.advance_payment_method == "delivered"
            or len(order) != 1
            or not order.company_id._bills_as_private_owner(order.partner_invoice_id)
        ):
            return super()._create_invoices(sale_orders)
        order._check_enpav_for_down_payment()
        shares = order._get_veterinary_shares()
        if not all(shares.values()):
            return super()._create_invoices(sale_orders)
        amount = self.fixed_amount
        veterinary = order.currency_id.round(
            amount * shares[True] / sum(shares.values())
        )
        invoices = self.env["account.move"]
        for kind, fixed in ((True, veterinary), (False, amount - veterinary)):
            self.fixed_amount = fixed
            invoices |= super(
                SaleAdvancePaymentInv,
                self.with_context(down_payment_share=(kind, shares[kind])),
            )._create_invoices(sale_orders)
        self.fixed_amount = amount
        return invoices

    def _prepare_down_payment_lines_values(self, order):
        lines, accounts = super()._prepare_down_payment_lines_values(order)
        if "down_payment_share" not in self.env.context:
            return lines, accounts
        kind, share = self.env.context["down_payment_share"]
        kept = [
            (line, account)
            for line, account in zip(lines, accounts, strict=True)
            if self._is_veterinary_down_payment(line) == kind
        ]
        if self.advance_payment_method == "fixed":
            # Odoo spread the amount over the whole order, not only this share.
            for line, _account in kept:
                line["price_unit"] = order.currency_id.round(
                    line["price_unit"] * order.amount_total / share
                )
        return [line for line, _account in kept], [account for _line, account in kept]

    def _is_veterinary_down_payment(self, line_vals):
        taxes = self.env["account.tax"].browse(line_vals["tax_id"])
        return self.env["product.product"]._is_billed_as_veterinary(taxes)
