from odoo import models, fields, api

class CrmLead(models.Model):
    _inherit = 'crm.lead'

    property_ids = fields.One2many('property', 'opportunity_id', string='Linked Properties', readonly=True)
    is_property_lead = fields.Boolean(string='Is Property Lead', default=False)

    @api.model
    def _cron_delete_orphan_opportunities(self):
        self.search([('is_property_lead', '=', True), ('property_ids', '=', False)]).unlink()