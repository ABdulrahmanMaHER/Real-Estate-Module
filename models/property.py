from odoo import models, fields, api
from odoo.exceptions import ValidationError
import datetime
import requests
import logging

from odoo.odoo.tools.populate import compute

_logger = logging.getLogger(__name__)

class Property(models.Model):
    _name = 'property'
    _description = 'Real Estate App'
    _order = 'date_availability asc'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _sql_constraints = [
        ('unique_name', 'unique(name)', 'THIS NAME IS ALREADY USED!'),
        ('not_null_name', 'CHECK(name IS NOT NULL)', 'PLEASE ENTER A VALID NAME!')
    ]

    image = fields.Image(string="Image", max_width=1920, max_height=1920)
    name = fields.Char(required=1, tracking=1, translate=1)
    ref = fields.Char(default='New', copy=0, readonly=1)
    description = fields.Text(translate=1)
    post_code = fields.Char(tracking=1, max_length=5, required=1, help="Please enter a valid 5-digit post code.")
    date_availability = fields.Date(default=datetime.date.today(), tracking=1)
    expected_selling_date = fields.Date(tracking=1)
    is_late = fields.Boolean(compute='check_expected_selling_date',store=1,string="Late ?")
    expected_price = fields.Float(digits=(0, 2), tracking=1)
    selling_price = fields.Float(digits=(0, 2), tracking=1)
    income = fields.Float(compute='price_diff', store=1)
    rooms = fields.Integer(compute="check_rooms_count", store=1)

    has_garage = fields.Boolean()
    garage_orientation = fields.Selection([
        ('north', 'North'),
        ('south', 'South'),
        ('east', 'East'),
        ('west', 'West')
    ], string="Garage Orientation", default='north', required=1)
    garage_area = fields.Float(required=1)

    has_garden = fields.Boolean()
    garden_area = fields.Float(string="Garden Area", required=1)

    has_facade = fields.Boolean()
    facades = fields.Integer(string="Number of Facades", required=1)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('sold', 'Sold'),
        ('closed', 'Closed')
    ], string='State', default='draft', tracking=1)
    salesperson = fields.Many2one('hr.employee', string="Salesperson",
                                  default=lambda self: self.env.user.employee_id, tracking=1, required=1)
    partner_id = fields.Many2one('res.partner', string="Owner", tracking=1)
    partner_phone = fields.Char(related='partner_id.phone', readonly=1, store=1)
    partner_email = fields.Char(related='partner_id.email', readonly=1, store=1)
    contract_file = fields.Binary(string="Signed Contract")
    contract_filename = fields.Char(string="Contract Filename",compute='compute_contract_filename', store=True)
    is_property_manager = fields.Boolean(compute='compute_is_property_manager', readonly=True)
    line_ids = fields.One2many('property.lines', 'property_id')
    active = fields.Boolean(default=1)
    opportunity_id = fields.Many2one('crm.lead', string='Opportunity', readonly=True, copy=False, tracking=True)

    @api.depends('partner_id')
    def compute_is_property_manager(self):
        for rec in self:
            rec.is_property_manager = rec.env.user.has_group("real_estate.manager_group_id")

    @api.constrains('expected_selling_date', 'date_availability')
    def _expected_selling_date_constraint(self):
        for rec in self:
            if rec.expected_selling_date and rec.date_availability:
                if rec.expected_selling_date < rec.date_availability:
                    raise ValidationError(
                        "YOU CAN NOT ENTER AN EXPECTED SELLING DATE THAT IS LESS THAN THE AVAILABILITY DATE!")

    @api.constrains('has_garden', 'has_facade', 'has_garage')
    def _fields_constraints(self):
        for rec in self:
            if rec.has_garden and rec.garden_area <= 0.0:
                raise ValidationError("PLEASE ENTER A VALID GARDEN AREA!")
            if rec.has_facade and rec.facades <= 0:
                raise ValidationError("PLEASE ENTER A VALID NUMBER OF FACADES!")
            if rec.has_garage and rec.garage_area <= 0.0 and not rec.garage_orientation:
                raise ValidationError("PLEASE ENTER A VALID GARAGE INFO!")

    @api.depends('line_ids')
    def check_rooms_count(self):
        for rec in self:
            rec.rooms = len(rec.line_ids)

    @api.depends('contract_file')
    def compute_contract_filename(self):
        for rec in self:
            if rec.contract_file:
                rec.contract_filename = f"{rec.partner_id.name}_{rec.name}_contract.pdf"
            else:
                rec.contract_filename = False

    @api.depends('expected_price', 'selling_price')
    def price_diff(self):
        for rec in self:
            rec.income = rec.selling_price - rec.expected_price

    def draft_act(self):
        for rec in self:
            if rec.state == 'draft':
                continue
            else:
                rec.p_history(rec.state, 'draft')
                rec.state = 'draft'

    def pending_act(self):
        for rec in self:
            if rec.state == 'pending':
                continue
            else:
                if not self.partner_id:
                    raise ValidationError("Property owner is required to set status to Pending.")
                rec.p_history(rec.state, 'pending')
                rec.state = 'pending'

    def sold_act(self):
        for rec in self:
            if rec.state == 'sold':
                continue
            else:
                if not self.partner_id:
                    raise ValidationError("Property owner is required to set status to Sold.")

                if not rec.contract_file:
                    raise ValidationError("A signed contract file is required to set status to Sold.")
                rec.p_history(rec.state, 'sold')
                rec.state = 'sold'

    def closed_act(self):
        for rec in self:
            if rec.state == 'closed':
                continue
            else:
                rec.p_history(rec.state, 'closed')
                rec.state = 'closed'

    def p_history(self, old, new, reason=" "):
        history_model = self.env['property.history']
        for rec in self:
            history_model.create({
                'user_id': rec.env.user.id,
                'property_id': rec.id,
                'old_status': old,
                'new_status': new,
                'reason': reason or '',
                'date': fields.Datetime.now(),
                'bedroom_ids': [(0, 0, {'description': line.description, 'area': line.area, 'type': line.type}) for line
                                in rec.line_ids]
            })

    def open_owner_action(self):
        self.ensure_one()
        domain = [('id', '=', self.partner_id.id)]
        return {
            'name': 'Open Owner',
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'view_mode': 'kanban,tree,form',
            'domain': domain,
            'target': 'current',
        }

    @api.depends('is_late')
    def check_expected_selling_date(self):
        today = fields.Date.today()
        properties = self.search([])

        for rec in properties:
            if (rec.expected_selling_date and rec.expected_selling_date < today
                    and rec.state not in ('sold', 'closed')):
                rec.is_late = True
            else:
                rec.is_late = False

    def _get_new_lead_stage(self):
        stage = self.env.ref('crm.stage_lead1', raise_if_not_found=False)
        if not stage:
            stage = self.env['crm.stage'].search([], order='sequence asc', limit=1)
        return stage

    def _create_opportunity(self):
        self.ensure_one()

        if self.opportunity_id and (not self.opportunity_id.active or self.opportunity_id.stage_id.is_won):
            self.opportunity_id = False

        salesperson_user = self.salesperson.user_id if self.salesperson else False

        if self.opportunity_id:
            # Still open — refresh instead of duplicating
            self.opportunity_id.sudo().write({
                'partner_id': self.partner_id.id if self.partner_id else False,
                'email_from': self.partner_id.email if self.partner_id else False,
                'phone': self.partner_id.phone if self.partner_id else False,
                'user_id': salesperson_user.id if salesperson_user else False,
                'date_deadline': self.expected_selling_date,
            })
            return

        stage = self._get_new_lead_stage()
        lead = self.env['crm.lead'].sudo().create({
            'name': f"Sale Opportunity for unit - {self.name}",
            'type': 'opportunity',
            'partner_id': self.partner_id.id if self.partner_id else False,
            'email_from': self.partner_id.email if self.partner_id else False,
            'phone': self.partner_id.phone if self.partner_id else False,
            'user_id': salesperson_user.id if salesperson_user else False,
            'date_deadline': self.expected_selling_date,
            'stage_id': stage.id if stage else False,
            'is_property_lead': True,
        })
        self.opportunity_id = lead.id

    def _update_opportunity(self):
        self.ensure_one()
        if not self.opportunity_id:
            _logger.warning("Property %s has no linked opportunity to update.", self.name)
            return

        salesperson_user = self.salesperson.user_id if self.salesperson else False

        self.opportunity_id.sudo().write({
            'partner_id': self.partner_id.id if self.partner_id else False,
            'email_from': self.partner_id.email if self.partner_id else False,
            'phone': self.partner_id.phone if self.partner_id else False,
            'user_id': salesperson_user.id if salesperson_user else False,
            'date_deadline': self.expected_selling_date,
        })

    def _mark_opportunity_won(self):
        self.ensure_one()
        if not self.opportunity_id:
            _logger.warning("Property %s marked sold with no linked opportunity to close.", self.name)
            return

        self.opportunity_id.sudo().write({'expected_revenue': self.income})
        if hasattr(self.opportunity_id, 'action_set_won'):
            self.opportunity_id.sudo().action_set_won()
        else:
            won_stage = self.env['crm.stage'].sudo().search([('is_won', '=', True)], limit=1)
            self.opportunity_id.sudo().write({'stage_id': won_stage.id, 'probability': 100})

    @api.model
    def create(self, vals):
        if vals.get('ref', 'New') == 'New':
            vals['ref'] = self.env['ir.sequence'].sudo().next_by_code('property_seq')
        return super().create(vals)

    def write(self, vals):
        old_states = {rec.id: rec.state for rec in self} if 'state' in vals else {}

        res = super().write(vals)

        if 'state' in vals:
            for record in self:
                if old_states.get(record.id) != record.state:
                    record._on_state_changed(record.state)
        elif ('partner_id' in vals or 'salesperson' in vals or 'expected_selling_date' in vals or
              'partner_email' in vals or 'partner_phone' in vals):
            for record in self:
                record._safe_sync_crm(record._update_opportunity)

        return res

    def _on_state_changed(self, new_state):
        self.ensure_one()
        self._send_test_webhook()

        if new_state == 'pending':
            self._safe_sync_crm(self._create_opportunity)
        elif new_state == 'sold':
            self._safe_sync_crm(self._mark_opportunity_won)
        elif new_state == 'draft':
            if self.opportunity_id and self.opportunity_id.active:
                self.opportunity_id.sudo().unlink()

    def _safe_sync_crm(self, method):
        if not self.env['ir.config_parameter'].sudo().get_param('real_estate.crm_sync_enabled', 'True') == 'True':
            return
        try:
            method()
        except Exception as e:
            _logger.error("CRM sync failed for property %s: %s", self.name, e)
            self.message_post(body=f"⚠️ CRM sync failed: {e}")  # visible to whoever's watching the record

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'closed'):
                raise ValidationError(
                    "You cannot delete a property unless it's in Draft or Closed state!"
                )
        return super().unlink()

    def action_open_opportunity(self):
        self.ensure_one()
        if not self.opportunity_id:
            return
        return {
            'name': 'Open Opportunity',
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'form',
            'res_id': self.opportunity_id.id,
            'target': 'current',
        }

    def change_status_wizard(self):
        self.ensure_one()
        return {
            'name': 'Open Status Wizard',
            'type': 'ir.actions.act_window',
            'view_id': self.env.ref('real_estate.view_property_status_wizard').id,
            'res_model': 'change.status',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_property_id': self.id},
        }

    def _send_test_webhook(self):
        self.ensure_one()
        webhook_url = "https://webhook.site/b2ec7b57-74fe-4454-8b62-e88b171bfbbe"

        payload = {
            "event": "property_state_changed",
            "property_id": self.id,
            "property_name": self.name,
            "new_state": self.state,
            "selling_price": self.selling_price
        }

        try:
            response = requests.post(
                webhook_url,
                json=payload,
                timeout=3
            )

            response.raise_for_status()
            _logger.info(f"Webhook delivered to testing site for Property {self.id}!")

        except requests.exceptions.RequestException as e:
            _logger.error(f"Test webhook failed: {e}")
            # # This still tells the queue engine to try again!
            # raise RetryableJobError("External server unreachable or timed out.")

    def generate_property_excel(self):
        return {
            'type': 'ir.actions.act_url',
            'url': f"/property/excel/report?ids={','.join(map(str, self.ids))}",
            'target': 'new'
        }


class Property_Lines(models.Model):
    _name = 'property.lines'
    _rec_name = 'ref'

    property_id = fields.Many2one('property', readonly=1)
    area = fields.Float()
    type = fields.Selection([
        ('bedroom', 'Bedroom'),
        ('living_room', 'Living Room'),
        ('kitchen', 'Kitchen'),
        ('bathroom', 'Bathroom'),
        ('dining', 'Dining Room'),
        ('family', 'Family Room'),
        ('laundry', 'Laundry Room'),
        ('nursery', 'Nursery Room'),
    ], string='Room Type', required=1)
    description = fields.Text()
    ref = fields.Char(default='New', readonly=1, string='Room', copy=0)

    @api.model
    def create(self, vals):
        if vals.get('area') < 10000 and vals.get('area') > 0:
            if vals.get('ref', 'New') == 'New':
                vals['ref'] = self.env['ir.sequence'].sudo().next_by_code('rooms_seq')
            return super().create(vals)
        else:
            raise ValidationError("PLEASE ENTER VALID AREA OF Room!")

    @api.constrains('area')
    def _check_area(self):
        for rec in self:
            if rec.area <= 0:
                raise ValidationError("PLEASE ENTER A VALID AREA OF Room!")
