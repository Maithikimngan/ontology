# Import vendor pricelist

Set vendor prices to auto-populate requests for quotations (RFQs) or purchase orders (POs) with the unit price, once the product is added, which reduces errors and saves time.

In Odoo, vendor pricelists can be added individually on the product form, or imported in bulk, via an XLSX or CSV file.

> **Important:** Please review this import guide before uploading vendor pricelists.

## On product form

To manually add the vendor price on the product form, go to the **Purchase app > Products > Products**, and click the desired product.

> **Note:** Product forms are accessible from multiple apps, such as **Sales**, **Inventory**, and **Manufacturing**.

In the **Purchase** tab of the product form, input the vendor and their price, to have this information auto-populate on a request for quotation each time the product is listed.

## Import vendor pricelist

To import vendor pricelists, ensure the XLSX or CSV file is accurately completed. The best way to obtain a correctly formatted template, including product names, references, and vendor details, is to first export a pricelist from the database.

Modify the exported file, as needed, then import it back into the Odoo database.

#### Common fields

Below is a list of commonly-used fields when importing vendor pricelists:

| Field name | Used for | Field in Odoo database | Technical name of field |
|---|---|---|---|
| Vendor | The only required field for creating a vendor pricelist record. This field specifies the vendor associated with the product. | **Vendor** field in the vendor pricelist of the product form. | `partner_id` |
| Product Template | The Odoo product the vendor pricelist entry is related to. | **Product** field in the vendor pricelist. | `product_tmpl_id` |
| Quantity | The minimum quantity required to receive the product at the specified price. | **Quantity** field in the vendor pricelist. (If not visible, enable it by clicking the **(adjust)** icon, and tick the **Quantity** checkbox) | `min_qty` |
| Unit Price | The purchase price for the product from the vendor. | **Price** field in the vendor pricelist. | `price` |
| Delivery Lead Time | Number of days before receiving the product after confirming a purchase order. | **Delivery Lead Time** field on the vendor pricelist. | `delay` |
| Sequence | Defines the order of vendors in the pricelist when multiple vendors are available. For example, if `Azure Interior` is listed first and Wood Corner second, their sequences would be `1` and `2`. | N/A | `sequence` |
| Company | Name of company the product belongs to. | **Company** field in the vendor pricelist. | `company_id` |
| External ID | Unique ID of a record used to update existing vendor pricelists. | N/A | `id` |

### Import records

With a template downloaded, fill out the XLSX or CSV file with the necessary information. After inputting everything, import the file back into the Odoo database, by going to **Purchase app > Configuration > Vendor Pricelists**.

On the page, click the **(gear)** icon in the top-left corner. In the drop-down menu that appears, click **Import records**.

Then, click **Upload File** in the upper-left corner, and after selecting the XLSX or CSV file, confirm the correct fields, and click **Import**.
