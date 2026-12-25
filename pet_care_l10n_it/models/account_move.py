from odoo import _, api, fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = "account.move"

    # Does not depend on the service or the owner: changing those later must not
    # change what an invoice was when it was posted.
    is_private_veterinary = fields.Boolean(
        string="Veterinary Invoice to a Private Owner",
        compute="_compute_is_private_veterinary",
        store=True,
        help="Reported to Sistema Tessera Sanitaria, so it cannot be sent to SdI.",
    )

    @api.depends(
        "move_type",
        "company_id",
        "commercial_partner_id",
        "reversed_entry_id",
        "invoice_line_ids.product_id",
        "invoice_line_ids.tax_ids",
    )
    def _compute_is_private_veterinary(self):
        for move in self:
            # A credit note is for whoever was invoiced, also if they are a
            # company by now.
            move.is_private_veterinary = (
                move.reversed_entry_id.is_private_veterinary
                or move._is_to_private_owner()
            ) and bool(move._get_veterinary_lines())

    def _is_to_private_owner(self):
        self.ensure_one()
        return self.is_sale_document(
            include_receipts=True
        ) and self.company_id._bills_as_private_owner(self.partner_id)

    def _get_service_lines(self):
        return self.invoice_line_ids.filtered(
            lambda line: line.display_type == "product"
        )

    def _get_veterinary_lines(self):
        # What a credit note takes back is what it was on the invoice, whether or
        # not the service was marked since.
        invoice = self.reversed_entry_id
        invoiced = invoice.invoice_line_ids.product_id
        return self._get_service_lines().filtered(
            lambda line: invoice.is_private_veterinary
            if line.product_id and line.product_id in invoiced
            else line.product_id._is_billed_as_veterinary(line.tax_ids)
        )

    def _post(self, soft=True):
        # A service or owner can have changed since the draft was made.
        self._compute_is_private_veterinary()
        self._check_veterinary_is_separate()
        return super()._post(soft)

    def _check_veterinary_is_separate(self):
        for move in self.filtered("is_private_veterinary"):
            others = move._get_service_lines() - move._get_veterinary_lines()
            if others:
                raise UserError(
                    _(
                        "The invoice to %(owner)s mixes veterinary services with "
                        "others. In Italy, veterinary services to private owners "
                        "are reported to Sistema Tessera Sanitaria and cannot go "
                        "through SdI, but the rest must. Put these on a separate "
                        "invoice:\n\n- %(others)s",
                        owner=move.partner_id.display_name,
                        others="\n- ".join(line.name or "/" for line in others),
                    )
                )

    # SdI

    def _get_sdi_refusal(self):
        return _(
            "Veterinary invoices to private owners cannot be sent to SdI. Report "
            "them to Sistema Tessera Sanitaria instead."
        )

    def _l10n_it_edi_ready_for_xml_export(self):
        # Odoo then does not offer SdI, and only sends the invoice to the owner.
        return super()._l10n_it_edi_ready_for_xml_export() and (
            not self.is_private_veterinary
        )

    def _l10n_it_edi_export_data_check(self):
        # For the ways to send that do not ask whether it is ready.
        errors = super()._l10n_it_edi_export_data_check()
        if self.filtered("is_private_veterinary"):
            errors["l10n_it_edi_move_private_veterinary"] = {
                "message": self._get_sdi_refusal()
            }
        return errors

    def _l10n_it_edi_send(self, attachments_vals):
        # Every way to send ends here, also when the file already existed.
        refused = self.filtered("is_private_veterinary")
        results = super(AccountMove, self - refused)._l10n_it_edi_send(attachments_vals)
        for move in refused:
            message = move._get_sdi_refusal()
            move.l10n_it_edi_header = message
            results[attachments_vals[move]["name"]] = {"error_message": message}
        return results
