from odoo import models, fields, api
from odoo.exceptions import ValidationError


class Change_Status_Wizard(models.TransientModel):
    _name = 'change.status'
    _description = 'Change Property Status Wizard'

    property_id = fields.Many2one('property', string='Property' , default=lambda self: self.env.context.get('active_id'),readonly=True)
    status = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending')
    ], string='Status', required=True)
    reason = fields.Char(string='Reason', required=True)

    def action_apply(self):
        self.ensure_one()
        active_ids = self.env.context.get('active_ids', [])

        properties_to_update = self.env['property'].browse(active_ids)

        non_closed_properties = properties_to_update.filtered(lambda p: p.state != 'closed')
        if non_closed_properties:
            raise ValidationError('THIS OPTION WORKS ONLY FOR "CLOSED PROPERTIES"!')

        for prop in properties_to_update:
            prop.state = self.status
            prop.p_history('closed', self.status, self.reason)
