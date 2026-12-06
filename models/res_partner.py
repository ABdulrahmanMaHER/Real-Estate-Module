from odoo import models, fields, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    property_ids = fields.One2many('property', 'partner_id',string="Properties",readonly=1)

