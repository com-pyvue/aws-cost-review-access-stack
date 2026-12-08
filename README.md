# PyVue AWS Billing Review access stack

Use the appropriate CloudFormation template after both parties sign your Billing Review order. Use the existing-export template if your CUR 2.0 export and Athena table are ready, or the setup template for a new export. It creates a role for PyVue to read your agreed CUR 2.0 data, a dedicated Athena workgroup, and an encrypted S3 bucket for temporary query results. All three live in your AWS account. The role reads the source data through Athena. It can write and delete temporary results in the dedicated bucket. Your account pays standard AWS query and storage charges.

## Set up with Codex or Claude Code

Open the release directory PyVue sent you in Codex or Claude Code, then paste this prompt.

> Set up PyVue Billing Review access using this repo. Ask me for any missing information and show me the CloudFormation changes before deploying.

The agent follows [AGENTS.md](AGENTS.md), uses your local AWS CLI profile, and waits for your approval before creating resources. Use the steps below if you prefer to deploy from the AWS console or CLI yourself.

## Use an existing CUR 2.0 export

- Use the AWS account and Region that own your CUR 2.0 S3 bucket and AWS Glue table. The table must be queryable in Athena's `AwsDataCatalog` and include resource IDs for the agreed billing period. Use a table with IAM-managed access. This version supports Glue tables where IAM controls access.
- If the export exists and the Athena table or billing history needs work, contact PyVue to check the existing export before creating a new one. Setup and backfill assistance are included in the Billing Review.
- Get the trusted role ARN and the external ID for your account from PyVue. Your AWS administrator should review the template and the requested permissions before deploying it.

### Deploy the review access stack

Open the release PyVue sends you and download [`billing-review-access.yaml`](billing-review-access.yaml) for that version. In [CloudFormation](https://console.aws.amazon.com/cloudformation), verify the account and Region, then select **Create stack → With new resources → Upload a template file**. Upload the file, name the stack `pyvue-billing-review`, and set the following parameters.

| Parameter | Value |
| --- | --- |
| `TrustedPyVueRoleArn` | The PyVue IAM role ARN provided to you. |
| `ExternalId` | The external ID PyVue supplied for this account. |
| `CurBucketName` | The bucket name from the Glue table's **Location**. |
| `CurDataPrefix` | The S3 key prefix containing the table data, for example `exports/my-cur/data/`. Use the path after the bucket name and include the trailing `/`. |
| `CurDatabaseName` and `CurTableName` | The Glue database and table names shown in Athena. |
| `CurKmsKeyArn` | Leave blank for SSE-S3. For data encrypted with a customer-managed KMS key, enter its key ARN and ensure the key policy allows the review role to decrypt the export. When the key policy delegates access to IAM in your account, the role policy created by this stack supplies the grant. |

Review the stack, acknowledge that CloudFormation will create IAM resources, and submit. After the stack reaches `CREATE_COMPLETE`, copy **ReviewRoleArn**, **AthenaWorkGroupName**, and **QueryResultsS3Uri** from the **Outputs** tab and send them to PyVue with the Region.

### AWS CLI

Run these commands from the directory containing the downloaded template. Replace the example values and verify the account returned by `get-caller-identity` before deploying.

```sh
review_region=us-east-1
review_stack=pyvue-billing-review

aws sts get-caller-identity --region "$review_region"
aws cloudformation deploy \
  --region "$review_region" \
  --stack-name "$review_stack" \
  --template-file billing-review-access.yaml \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides \
    TrustedPyVueRoleArn=arn:aws:iam::111122223333:role/replace-with-pyvue-role \
    ExternalId=replace-with-pyvue-external-id \
    CurBucketName=replace-with-your-cur-bucket \
    CurDataPrefix=exports/my-cur/data/ \
    CurDatabaseName=your_cur_database \
    CurTableName=your_cur_table

aws cloudformation describe-stacks \
  --region "$review_region" \
  --stack-name "$review_stack" \
  --query 'Stacks[0].Outputs' \
  --output table
```

If you use a customer-managed KMS key for the export, add `CurKmsKeyArn=...` to `--parameter-overrides`.

## Set up a new CUR 2.0 export

Use [`cur-setup-access.yaml`](cur-setup-access.yaml) when the customer needs a new export. This one stack creates a private S3 bucket, an export with resource IDs for the account being reviewed, a dedicated AWS Glue database and crawler, and temporary access for PyVue. It also creates the review workgroup and temporary results bucket. Deploy it in **US East (N. Virginia), `us-east-1`**, in the AWS account that can export the agreed account's billing data. Confirm that storing the export in this Region is acceptable.

1. Download `cur-setup-access.yaml` from the release PyVue sends you. In [CloudFormation](https://us-east-1.console.aws.amazon.com/cloudformation/home?region=us-east-1), select **Create stack → With new resources → Upload a template file**. Upload the file and name the stack `pyvue-cur-setup`.
2. Enter the parameters below. Review the changes, acknowledge that CloudFormation will create IAM resources, and deploy the stack.
3. After the stack reaches `CREATE_COMPLETE`, send the outputs to PyVue through your agreed contact channel. PyVue verifies the first delivery, sets up the Athena table, and checks the agreed billing history. AWS controls the delivery and backfill dates.

| Parameter | Value |
| --- | --- |
| `ReviewedAccountId` | The 12-digit account ID on your order. When deploying in an AWS Organizations management account, enter the ID of the account being reviewed. |
| `TrustedPyVueRoleArn` and `ExternalId` | The two values PyVue sends you for this account. |
| `SetupAccessExpiresAt` | The agreed UTC cutoff for the setup role. Enter the timestamp PyVue sends you in the form `YYYY-MM-DDThh:mm:ssZ`. |
| `EnableSupportAccess` | Choose `true` if you approve PyVue opening and following up on the backfill case. AWS grants case access at the account level. With the default `false`, PyVue prepares the request for your administrator to send. |

If you use the AWS CLI, run this in the directory containing the template. Use the values from your order and setup instructions in place of the examples.

```sh
aws sts get-caller-identity --region us-east-1
aws cloudformation deploy \
  --region us-east-1 \
  --stack-name pyvue-cur-setup \
  --template-file cur-setup-access.yaml \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides \
    ReviewedAccountId=123456789012 \
    TrustedPyVueRoleArn=arn:aws:iam::111122223333:role/replace-with-pyvue-role \
    ExternalId=replace-with-pyvue-external-id \
    SetupAccessExpiresAt=2027-01-15T12:00:00Z
```

Add `EnableSupportAccess=true` to the parameter overrides if approved. For AWS Organizations, AWS may limit historical data to the period available to the exporting account. The export, AWS Glue crawler runs, storage and Athena queries may incur standard AWS charges.

### PyVue setup after deployment

- Get the CloudFormation outputs. Check that `ExportArn` is in the expected billing account and that the export query filters to `ReviewedAccountId` before requesting backfill. Wait until AWS delivers the current-period manifest under `pyvue/pyvue-billing-review-ACCOUNT_ID/metadata/BILLING_PERIOD=YYYY-MM/` in `ExportBucketName`.
- Use the temporary `SetupRoleArn` to run `aws glue start-crawler --name CRAWLER_NAME --region us-east-1` with the `CrawlerName` output. After it completes successfully, use `ReviewRoleArn` to look up the table in `GlueDatabaseName`. Confirm there is one table pointing to the export's `data/` location, and query that table through `AthenaWorkGroupName`. The crawler has no recurring schedule.
- Request the agreed historical months using the **Data Exports export name** in the AWS Support case. If approved, open AWS Support Center as the setup role with the helper below. AWS rejects the standard console Switch Role flow for an external ID. The helper assumes the role using your AWS CLI profile and opens the AWS console locally.

  ```sh
  python3 scripts/open-setup-console.py --profile YOUR_PYVUE_PROFILE --role-arn SETUP_ROLE_ARN
  ```

- After AWS delivers the backfilled periods, run the crawler again. Verify the account ID, resource ID column, and delivered billing months through the review workgroup. The setup role expires at `SetupAccessExpiresAt`. The review role remains available until the customer removes the stack.

## Remove access

Once the review queries have finished, delete the stack you deployed in CloudFormation. Deletion removes PyVue's roles and the review workgroup and empties and deletes the temporary results bucket. The source export, export bucket and delivery policy, and the Glue database, crawler, and its role stay in your account. Your administrator can run the retained crawler to register future billing periods. For future reviews, use the existing-export template. While the stack is active, Amazon S3 expires temporary results after seven days.

For the new-export stack, use `review_stack=pyvue-cur-setup` and `review_region=us-east-1` below.

```sh
aws cloudformation delete-stack --region "$review_region" --stack-name "$review_stack"
aws cloudformation wait stack-delete-complete --region "$review_region" --stack-name "$review_stack"
```

Keep the report PyVue delivered. If deletion fails, send PyVue the failed resource and reason from the stack's **Events** tab.
