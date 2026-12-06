# Pricelists, discounts, and formulas

Odoo *Sales* has a useful pricelist feature that can be tailored to fit any unique pricing strategy.

A *pricelist* is a list of prices (or price rules) that Odoo uses to determine the appropriate price for a customer. These pricelists can be set with specific criteria (such as time periods, minimum quantity sold, and more) in order to apply certain prices or discounts.

Pricelists suggest certain prices, but they can always be overridden on the sales order.

## Pricelists

After activating and saving the **Pricelists** feature, the **Settings** page reloads and, from here, either select the **Pricelists** link (beneath the **Pricelists** feature on the **Settings** page), or navigate to **Sales app > Products > Pricelists**.

Either option reveals the **Pricelists** page, in which pricelists can be created and/or modified at any time.

> **Note:** The **Public Pricelist** is the default pricelist used with Odoo *Sales* and *eCommerce*. This pricelist is applied by default, if there are no matching criteria.

From the **Pricelists** page, either select the desired pricelist to edit, or click **New** to create a new pricelist, which reveals a blank pricelist form that can be configured in a number of different ways.

When creating a new pricelist, start by adding a name for the pricelist at the top of the form, in the blank field. Next, select which **Currency** should be used.

Then, if working in a multi-company environment, select which company this pricelist should apply to in the **Company** field. If this field is left blank, the pricelist is automatically applied to all companies in the database.

### Price Rules tab

The **Price Rules** tab functionality on a pricelist form varies depending on the **Pricelists** setting chosen: either **Multiple prices per product** or **Advanced price rules (discounts, formulas)**.

However, the **Time-based rules** tab and **Configuration** tab are always the same, regardless of the chosen **Pricelists** setting.

#### Multiple prices per product

With the **Multiple prices per product** setting activated, the **Price Rules** tab on pricelist forms provides the option to add specific products, with a specific price, to a pricelist.

To add a specific product and price to a pricelist form, click the **Price Rules** tab, then click **Add a line** in the **Products** column. Then, select the desired product for which a specific price should be applied.

Next, if necessary, select a product variant under the **Variants** column (e.g. a specific product size, color, etc.). If no variants are selected, then this price will apply to all variants of the product.

If a minimum amount of the product must be purchased in order to apply the specific price, enter the amount under the **Min. Quantity** column.

To configure the price of the product for this specific pricelist, enter the desired amount under the **Price** column. Then, there is the option to add a **Start Date** and **End Date** to the configured product price, if desired.

To add another product line, click **Add a line** again, and repeat the process. There is no limit to how many products can be added in the **Price Rules** tab of a pricelist form.

For more information, check out the following section: Multiple prices per product.

### Configuration tab

Under the **Configuration** tab, there are a few options that can further customize the pricelist.

#### Show discount percentage to customers

In the **Discounts** section, there is a **Discount Policy** label with two radio options to choose from: **Discount included in the price** or **Show public price & discount to the customer**.

If **Discount included in the price** is selected, the price shown to the customer already accounts for the discount being applied. However, if **Show public price & discount to the customer** is selected, the customer sees the actual public price *and* how much they are saving with this pricelist discount.

## Advanced price rules

The **Advanced price rules (discounts, formulas)** pricelist feature provides the option to set price change rules based on discounts and formulas. These changes can be relative to the product list/catalog price, the product's cost, or another pricelist.

To use advanced pricing rules, with discounts and formulas, select the **Advanced price rules (discounts, formulas)** option, after enabling the **Pricelists** feature on the *Sales* app setting page (**Sales app > Configuration > Settings**), and click **Save**.

On the pricelist form, under the **Price Rules** tab, click **Add a line** to add an advanced price rule. Doing so reveals a **Create Pricelist Rules** pop-up form, in which the advanced rule is configured.

### Price computation

On this form, first choose one of the three **Computation** options:

- **Fixed Price**: the price computation is based on a fixed price.
- **Discount**: the price computation is based on a discount.
- **Formula**: the price computation is based on a formula.

> **Note:** Each **Computation** option reveals its own computation-specific fields on the form.

If **Fixed Price** is selected, enter the desired price in the **Fixed Price** field below. If **Discount** is selected, enter the desired discount percentage in the **Discount** field that appears.

If **Formula** is selected, a number of configurable options appear.

To configure the **Formula** computation option, start by selecting an option from the **Based on** field: **Sales Price**, **Cost**, or **Other Pricelist**. This determines what the advanced price rule formula will be based on.

Next, in the **Discount** field, determine how much of a discount should be applied. It should be noted that a mark-up can be applied by setting a negative discount in this field.

> **Example:** To formulate a 100% markup (or 2 times the cost of the product), with a $5 minimum margin, set the **Based on** field to **Cost**, the **Discount** to `-100`, and the **Margins** to `5`. This is often seen in retail situations.

Then, in the **Extra Fee** field, specify a fixed amount to add (or subtract) to the amount calculated with the discount. After that, enter a desired figure in the **Rounding Method** field. The rounding method sets the price so that it is a multiple of the value in the field.

> **Note:** Rounding is applied *after* the discount and *before* the surcharge.

Lastly, specify the minimum amount of margin over the base price in the **Margins** field.

### Conditions

At the bottom of the **Create Pricelist Rules** pop-up form is the **Conditions** section.

Here, start by selecting one of the options in the **Apply On** field:

- **All Products**: the advanced pricelist rule will be applied to all products.
- **Product Category**: the advanced pricelist rule will be applied to a specific category of products.
- **Product**: the advanced pricelist rule will be applied to a specific product.
- **Product Variant**: the advanced pricelist rule will be applied to a specific product variant.

If any of those options, apart from **All Products**, are selected, a new option-specific field appears, in which the specific **Product Category**, **Product**, or **Product Variant** must be chosen.

Then, select a minimum quantity to be applied to the advanced pricelist rule in the **Min. Quantity** field. Lastly, select a range of dates for the pricelist item validation in the **Validity** field.

Once all configurations are complete, either click **Save & Close** to save the advanced pricelist rule, or click **Save & New** to immediately create another advanced pricelist rule on a fresh form.

> **Note:** If a price rule is set for a particular product, and another one for its product category, Odoo takes the rule of the product itself.
