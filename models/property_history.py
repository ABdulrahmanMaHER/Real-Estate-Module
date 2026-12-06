from odoo import models, fields,api

class Property_History(models.Model):
    _name = 'property.history'
    _description = 'History of Properties'
    _rec_name ='user_id'
    _order = 'date desc'

    user_id = fields.Many2one('res.users')
    property_id=fields.Many2one('property')
    old_status = fields.Char()
    new_status = fields.Char()
    reason=fields.Char()
    date=fields.Datetime()
    bedroom_ids=fields.One2many('property.history.bedrooms','bedroom_id')

    @api.depends('property_id')
    def _delete_no_property_records(self):
        for record in self:
            if not record.property_id:
                record.unlink()









