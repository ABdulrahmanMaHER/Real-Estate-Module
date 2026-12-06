{
    'name': 'Real Estate',
    'author': 'Abdulrahman Maher',
    'version': '17.0.0.1.0',
    'depends': ['base','mail','contacts','web','hr','crm'],
    'data': [
      'security/security.xml',
      'security/ir.model.access.csv',
      'data/seq.xml',
      'xml_files/property_base_menu.xml',
      'xml_files/property_view.xml',
      'xml_files/property_history_view.xml',
      'xml_files/res_partner_view.xml',
      'xml_files/crm.xml',
      'wizard/status_wizard.xml',
      'reports/property_report.xml'
    ],
    'category': '',
    'license': 'LGPL-3',
    'images': ['static/description/icon.png'],
    'assets': {
        'web.assets_backend': [
            "real_estate/static/src/components/property_list/property_list.js",
            "real_estate/static/src/components/property_list/property_list.xml",
            "real_estate/static/src/components/property_list/property_list.css",
            "real_estate/static/src/components/property_list/price_tage.js",
            "real_estate/static/src/components/property_list/price_tage.xml",
            "real_estate/static/src/components/property_list/info_box.js",
            "real_estate/static/src/components/property_list/info_box.xml",
            "real_estate/static/src/components/property_list/use_auto_focus.js",
            "real_estate/static/src/components/property/property.css",
        ],
        'web.report_assets_common': [
            'real_estate/static/src/components/property/fonts.css',
        ],
    },
    'application': True,
    'license': 'LGPL-3',
}