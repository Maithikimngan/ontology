# Lot numbers

*Lots* are one of the two ways to identify and track products in Odoo. They typically represent a specific batch of products that were received, stored, shipped, or manufactured in-house.

Manufacturers assign lot numbers to groups of products sharing common properties, facilitating end-to-end traceability through their lifecycles.

Lots are useful for managing large quantities of manufactured or received products, aiding in tracing items back to their group, particularly for product recalls or expiration dates.

## Enable lots & serial numbers

To track products using lots, enable the *Lots & Serial Numbers* feature. Go to the **Inventory app > Configuration > Settings**, scroll down to the **Traceability** section, and tick the checkbox next to **Lots & Serial Numbers**. Then, click **Save**.

## Track by lots

Once the **Lots & Serial Numbers** feature is activated, configure individual products to be tracked using lots. To do this, go to **Inventory app > Products > Products**, and choose a product to configure.

On the product form, go to the **Inventory** tab. In the **Traceability** section, select the **By Lots** option in the **Tracking** field. Now, new or existing lot numbers can be assigned to newly-received or manufactured batches of this product.

> **Important:** If a product has stock on-hand prior to activating tracking by lots or serial numbers, a warning message appears. Use an inventory adjustment to assign lot numbers to existing products in stock.

## Assign lots for shipping and receiving

Assign new lot numbers to incoming goods on the receipt form. When shipping outgoing goods, select products with specific lot numbers on the delivery order form.

### On receipts

Assigning new or existing lot numbers to incoming goods can be done directly on receipts.

To begin, go to the **Purchase** app to create and confirm a PO for products tracked by lot numbers. Then, click the **Receipt** smart button that appears at the top of the page to navigate to the warehouse receipt form.

> **Note:** Alternatively, navigate to an existing receipt by going to the **Inventory** app, clicking the **Receipts** Kanban card, and choosing the desired receipt.

> **Important:** Clicking **Validate** before assigning a lot number triggers an error, indicating that a lot number **must** be assigned before validating the receipt.

On the receipt form, on the product line in the **Operations** tab, select the list icon to the right of the product that is tracked by lot numbers.

Doing so opens the **Open: Stock move** pop-up window, where the **Lot/Serial Number** and **Quantity** are assigned.

The two ways to assign lot numbers: **manually** and **importing**.

#### Manual assignment

To manually assign lot numbers, click **Add a line**. Input the **Lot/Serial Number**, **Store To** location for the lot, **Quantity**, and **Destination Package**, if any.

> **Note:** To assign multiple lot numbers, or store to multiple locations, click **Add a line**, and type a new **Lot/Serial Number** for additional quantities. Repeat until the total in the **Quantity** column matches the **Demand** at the top.

### On delivery orders

Odoo makes it possible to specify which lot numbers for a product are chosen for outgoing shipment on a delivery order form.

To begin, create or select an existing quotation from the **Sales** app. After confirming the SO, the **Delivery** smart button becomes available. Click the **Delivery** smart button to view the warehouse receipt form for that specific SO.

> **Note:** Alternatively, navigate to delivery orders by going to the **Inventory** app, and clicking the **Delivery Orders** kanban card.

Clicking the **Delivery** smart button opens the the delivery order form, where lot numbers are picked for delivery. In the **Operations** tab, click the list icon to the right of the product that is tracked by lot numbers. Clicking that icon reveals a **Open: Stock move** pop-up window.

In the pop-up window, the chosen lot number and its storage location is displayed in the **Pick From** column, with the with the full **Quantity** taken from that specific lot (if there is enough stock in that particular lot).

If there is insufficient stock in that lot, or if partial quantities of the **Demand** should be taken from multiple lots, change the **Quantity** directly.

> **Note:** The lot automatically chosen for delivery orders varies, depending on the selected removal strategy (FIFO (First In, First Out), LIFO (Last In, First Out), or FEFO (First Expiry, First Out)). It also depends on the ordered quantity, and whether the lot's on-hand quantity is enough to fulfill the order.

Repeat the above steps to select enough lots to fulfill the **Demand**, and click **Save** to close the pop-up window. Lastly, click the **Validate** button on the DO to deliver the products.

## Lot management

Manage and view existing lot numbers for products in the **Lot/Serial Numbers** dashboard by going to **Inventory app > Products > Lots/Serial Numbers**.

By default, lot numbers are grouped by product, and selecting the drop-down menu for each product displays the existing lot numbers. Select a lot number to modify or add details linked to the lot. Lot numbers can also be created from this page, by clicking the **New** button.

### Modify lot

Clicking a lot from the **Lot/Serial Number** dashboard reveals a separate page where additional information can be provided about the lot.

> **Tip:** Odoo automatically generates a new **Lot/Serial Number** to follow the most recent number. However, it can be edited, by clicking the line under the **Lot/Serial Number** field, and changing the generated number to any desired one.

On the lot number form, the following fields can be modified:

- **Lot/Serial Number**: change the lot number linked to the **Product**
- **Internal Reference**: records an alternative lot/serial number used within the warehouse that differs from the one used by the supplier manufacturer.
- **Company**: specify the company where the lot number is available.
- **Description**: add extra details about the lot or serial number in this text field.

> **Important:** On existing lots, the **Product** and **On Hand Quantity** fields **cannot** be modified, as the lot numbers are linked with existing stock moves.

### Reserve lot number for a product

To create a lot number for a product, begin by going to **Inventory app > Products > Lot/Serial Numbers**, and click **New**.

> **Important:** Creating a lot number reserves it for a product but **does not** assign it. To assign lot numbers, refer to the section on assigning lot numbers on receipts.

> **Tip:** While Odoo automatically generates a new **Lot/Serial Number** to follow the most recent number, it can be edited and changed to any desired number, by clicking the line under the **Lot/Serial Number** field on the lot form, and changing the generated number.

Once the new **Lot/Serial Number** is generated, click the blank field next to **Product** to reveal a drop-down menu. From this menu, select the product to which this new number will be assigned.

> **Example:** The lot number, `000001`, is created for the product, `Drawer Black`.

After a new lot number has been created, saved, and assigned to the desired product, the lot number is saved as an existing lot number linked to the product, and can be selected when assigning lot numbers to products on a receipt, or when making an inventory adjustment.

> **Example:** After creating the lot number, `000001` appears as an option for `Drawer Black` when assigning lot numbers on the **Inventory Adjustment** page.
