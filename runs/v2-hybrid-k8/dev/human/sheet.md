# Human grading: run v2-hybrid-k8, split dev, 20 answers

Grade each answer against the reference answer:
- correct: has every key fact of the reference, nothing contradicts it (extra true details are fine)
- partial: some key facts missing, or it hedges where the reference is clear; what it says is right
- wrong: contradicts the reference or misses the main point

Write correct, partial or wrong after each "Grade:". Do not look at runs/*/judge/ before you finish.

## q010

**Question:** lost my odoo API key for silverfin, can I view it again?

**Reference:** No, the key can only be copied at creation; create a new one and delete the old one.

**Answer:**

No, you cannot view it again. The API key can be copied only at its creation and cannot be retrieved later [1]. If you need it again, create a new API key and delete the old one [1].

Grade: 

## q011

**Question:** need to reset a submitted VAT return entry back to draft, how?

**Reference:** The Lock Tax Return date must be removed using a lock date exception. An Accounting administrator creates it in Accounting > Accounting > Lock Dates by removing the date and choosing who it applies to and for how long.

**Answer:**

To reset a submitted tax return entry to draft, click the vertical ellipsis icon on the tax return line, select View Entry, and then choose Reset to Draft [1]. The Lock Tax Return date must first be removed manually using a lock date exception [1]. You can view or edit the current Lock Tax Return date at Accounting > Accounting > Lock Dates [6]. The excerpts do not explain how to create a lock date exception.

Grade: 

## q013

**Question:** which bank sync provider do I use for a US bank account

**Reference:** Plaid is the third-party provider supported in the United States of America and Canada.

**Answer:**

Plaid is the third-party provider listed as supported in the United States of America [1]. When connecting a bank, you can change the default third-party provider to Plaid if necessary [1].

Grade: 

## q015

**Question:** what's the value cap for the Import OSS scheme?

**Reference:** The Import OSS scheme covers goods valued at or below €150.

**Answer:**

The Import OSS scheme covers goods valued at or below €150 [1].

Grade: 

## q017

**Question:** With an early payment discount, when is the tax reduced? options?

**Reference:** The tax reduction setting can be Always (upon invoice), On early payment, or Never.

**Answer:**

You configure the tax reduction on the payment term, with the Early Discount checkbox enabled, and choose one of three options [1]. With **Always (upon invoice)**, the tax is always reduced, and the base is the discounted amount whether or not the customer benefits from the discount [1]. With **On early payment**, the tax is reduced only if the customer pays early [1]. With **Never**, the tax is never reduced, and the base is the full amount [1].

Grade: 

## q026

**Question:** new account 131200 - which group does it fall into by default?

**Reference:** Groups are assigned automatically from the code, so 131200 goes into group 131000.

**Answer:**

By default, groups are handled automatically based on the account code, so a new account 131200 is part of the group 131000 [1]. You can instead set a specific group in the Group field under View [1].

Grade: 

## q028

**Question:** where do I start an annual report for the auditors?

**Reference:** Go to Accounting > Review > Annual Report and click New; it's edited through the Knowledge app interface.

**Answer:**

Go to Accounting > Review > Annual Report and click New [1]. Enter a Title and, if necessary, update the start and end Dates of the period covered [1]. Then click Save to create a Draft annual report card in the Annual Reports Kanban view [1].

Grade: 

## q029

**Question:** can I put a fixed due date AND an installment payment term on the same invoice? and how do customers see the installment dates?

**Reference:** No, a record has either payment terms or a due date, not both. Tick Show installment dates on the payment term to show each installment and its due date on the invoice.

**Answer:**

No, a record can have either a due date or payment terms, but not both [3][7]. To show customers the installment dates, tick the Show installment dates checkbox on the payment terms, which displays each payment and its due date on the invoice report [2].

Grade: 

## q032

**Question:** paying 5 bills from the same vendor - can I make it one payment instead of five?

**Reference:** Yes, enable the Group Payments option when registering the payment on multiple bills.

**Answer:**

Yes. Select the bills, then enable the Group Payments option so that all payments from the same contact are combined into a single payment [2].

1. Go to Accounting > Vendors > Bills/Refunds, group by Payment Method in the search bar, and select the bills [2].
2. Click Pay, then select the Journal and the Payment Date [2].
3. Enable Group Payments, then click Create payment [2].

Grade: 

## q038

**Question:** we enabled hash on the sales journal by mistake, can we turn it off?

**Reference:** Not once an entry is posted in that restricted journal: the feature can't be disabled and secured entries can't be edited.

**Answer:**

If the sales journal already has a posted entry, you cannot turn the feature off. Once you post an entry in a restricted journal, you cannot disable the feature anymore [1][7].
The documentation only states this restriction applies after posting, and it does not describe how to disable the option beforehand [1][7].
The option is in Accounting > Configuration > Journals, on the Advanced Settings tab of the sales journal [1].
If you have not posted any entries yet, check that setting now [1][7].

Grade: 

## q046

**Question:** what's the CABA journal I keep seeing?

**Reference:** It's the Cash Basis Taxes journal; by default its entries are named with the CABA short code.

**Answer:**

CABA is the default short code for the Cash Basis Taxes journal, and its journal entries are named using that code [1]. You define this journal after enabling Cash Basis in Accounting > Configuration > Settings, and you can change its name, type, or short code from there [1]. When Cash Basis is enabled, an additional entry is created upon reconciling the invoice or bill with the payment to record the tax at that point [4].

Grade: 

## q052

**Question:** Two fiscal positions match the same customer — which one gets applied?

**Reference:** The fiscal positions' sequence decides: the first one in the sequence whose conditions are met is applied.

**Answer:**

The fiscal position that comes first in the sequence is applied when several fiscal positions have their conditions met at the same time [1]. For example, if the first one targets a country and the second targets a country group that includes that country, only the first is applied to customers from that country [1].

Grade: 

## q063

**Question:** Batching SEPA vendor payments — can I mix check and SEPA payments in one batch, and what pain format will the export be?

**Reference:** No, all payments in a batch must use the same payment method. The SEPA XML is PAIN.001.001.09 by default.

**Answer:**

The excerpts do not explicitly say whether check and SEPA payments can be mixed in one vendor batch. The only related guidance is the Ponto workflow, which says to select the same bank journal and payment method when creating a batch [7]. For the export format, Odoo's SEPA XML files use PAIN.001.001.09 by default [3]. You can change the format in the bank journal under the Outgoing Payments tab, in the XML Format field [6]. Note that PAIN.001.001.03 is being deprecated in November 2026 [6].

Grade: 

## q074

**Question:** can a journal auto-send copies of invoices to my accountant's email? multiple addresses?

**Reference:** Yes, set Send Copy To in the journal's Advanced Settings (records are sent as XML); separate several addresses with ; without a space.

**Answer:**

Yes, sales and purchase journals can automatically send all of their invoices and bills to external email addresses, in XML format, by entering the address in the journal's Send Copy To field under Advanced Settings [1][2]. Multiple addresses are allowed; separate them with a semicolon and no space, for example sample1@example.com;sample2@example.com [1].

Grade: 

## q075

**Question:** I need daily rate updates, and at month end I want to book unrealized FX gains/losses on my USD bank. how?

**Reference:** In Settings > Currencies set the Automatic Currency Rates Interval to Daily. Then open Accounting > Review > Unrealized Currencies and click the Adjustment Entry button.

**Answer:**

1. Go to Accounting > Configuration > Settings, find Automatic Currency Rates in the Currencies section, and change the Interval from Manually to Daily [3].
2. Set the default journal and Gain and Loss accounts under the Default Accounts section of Settings [6].
3. At month end, go to Accounting > Review > Unrealized Currencies [1].
4. Set the report's Date, and set the Reversal Date so Odoo reverses the booking entry [1].
5. Click Adjustment Entry, then select a Journal, an Expense Account, and an Income Account to process the unrealized gains or losses [1].
6. After posting, confirm the Adjustment column shows 0.00 [1].

Grade: 

## q077

**Question:** if I cancel a loan what happens to the entries that were already posted

**Reference:** When a loan is cancelled, all its entries are deleted, even those already posted.

**Answer:**

According to the documentation, a loan can be cancelled, and in that case all entries will be deleted even if they were already posted [1].

Grade: 

## q078

**Question:** Do SEPA direct debit mandates ever expire on their own?

**Reference:** Yes, mandates are automatically closed 36 months after the date of the last collection.

**Answer:**

Yes, mandates are automatically closed 36 months after the date of the last collection [1]. Closed or revoked mandates cannot be reactivated [1].

Grade: 

## q080

**Question:** can I do an internal transfer if I only have one bank account set up?

**Reference:** No. At least two bank or cash accounts are needed to make internal transfers.

**Answer:**

No, you cannot make an internal transfer with only one bank account. At least two bank or cash accounts are needed to make internal transfers [1].

Grade: 

## q086

**Question:** Two of my reconciliation models both match the same transaction. Which one wins?

**Reference:** The first model in the sequence of models is applied.

**Answer:**

If a record matches several automated reconciliation models, the first one in the sequence of models is applied [5]. You can change the order by dragging and dropping the handle icon next to each model's name [5].

Grade: 

## q090

**Question:** I enter 8.26€ excl. with 21% VAT and get 9.99, not 10. why

**Reference:** Because 8.26€ * 1.21 = 9.99€; registering the price tax-excluded gives 9.99€ tax-included.

**Answer:**

Registering 8.26€ without tax at 21% gives a tax-included total of 9.99€, because 8.26€ × 1.21 = 9.99€ [3]. This matches the default quotation result of 8.26€ + 1.73€ = 9.99€ [1]. To get 10€ tax-included, the excerpts describe creating a B2C pricelist and a B2C fiscal position, with the product's B2C price set at 10€ [1][7]. Alternatively, a 10€ tax-included price splits into 8.26€ plus 1.74€ tax [3].

Grade: 
