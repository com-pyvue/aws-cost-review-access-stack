# Set up PyVue Billing Review access

Use this workflow when the customer asks you to deploy an access stack. Start after both parties have signed the Billing Review order and the customer has received PyVue's setup instructions. The customer starts from the repo's `main` branch. Use the template from their local checkout and record its commit for the preview. The [README](README.md) has the parameter definitions and manual console steps.

## Confirm the account and choose the template

1. Ask for the intended AWS CLI profile and Region if they are missing. Use the customer's existing AWS login. Run `aws sts get-caller-identity` with the chosen `--profile` and `--region`, and verify the account against the order and setup instructions. Use that profile and Region explicitly in every AWS command. If authentication fails, let the customer sign in locally. Never ask for passwords, access keys, or session tokens.
2. Ask whether a CUR 2.0 export is already available for the agreed account and billing period. Use read-only AWS metadata to fill in what you can. Ask only for missing details or to resolve multiple matches.

   - **Existing export.** Use `billing-review-access.yaml` with stack name `pyvue-billing-review` in the account and Region that own the export bucket and Athena table. Identify the IAM-managed Glue database and table in Athena's `AwsDataCatalog`. Use the bucket and data prefix from the table's S3 location, including the trailing slash. Ask for `CurKmsKeyArn` if a customer-managed key protects the export, and have the customer confirm that its key policy permits the review role to use it. If the table, resource IDs, or agreed history are missing or uncertain, ask the customer to confirm the existing export with PyVue before you create a new one.
   - **New export.** Use `cur-setup-access.yaml` with stack name `pyvue-cur-setup` in `us-east-1`. Confirm that the customer approves storing the export there. Verify that the deploying account can export billing data for the `ReviewedAccountId` on the order. The deploying account can be an AWS Organizations management account. Use the UTC cutoff PyVue supplied for `SetupAccessExpiresAt`. Keep `EnableSupportAccess` set to `false` unless the customer explicitly approves account-level AWS Support case access for PyVue.

Both templates take the PyVue role ARN and per-customer external ID from PyVue's setup instructions. Fill in the confirmed parameters in a private CloudFormation JSON parameter file outside the repo, with permissions restricted to the customer. Use the standard `ParameterKey` and `ParameterValue` fields. Have the customer enter the external ID in that file locally and provide its path. Pass it as `--parameters file://PATH`. Keep the external ID out of chat, command arguments, debug output, and Git. If the customer prefers to enter it in the AWS console, guide them through the README.

## Preview, approve, and deploy

1. Check the stack name with `describe-stacks`. If a matching stack already exists, show its status and stop before creating, updating, or deleting anything. For an unfinished preview, inspect the existing change set and confirm its template and inputs before seeking approval. If you cannot tell why a lookup failed, resolve that before continuing.
2. Validate the template with `validate-template --template-body file://PATH`. Use `create-change-set --change-set-type CREATE --capabilities CAPABILITY_IAM` with the selected stack name, a unique change set name, `--template-body file://PATH`, and the parameter file. This registers a preview in CloudFormation. The stack's AWS resources are only provisioned after execution. Record the returned change set ARN. Use `wait change-set-create-complete` and `describe-change-set` for that ARN. Limit the displayed response to status and resource changes.
3. Show the AWS account, Region, stack name, template filename and Git commit, IAM grants, and resources that will be created. Explain what stays after stack deletion. The existing export stays in place. For a new export, the export, its bucket and bucket policy, and the Glue database, crawler, and crawler role are retained. In both cases, stack deletion removes PyVue's access roles, the review workgroup, and the temporary results bucket. Wait for the customer to explicitly approve the preview.
4. Run `execute-change-set` using that same approved ARN. Wait for `stack-create-complete` and verify `CREATE_COMPLETE`. If deployment fails, report the failing CloudFormation resource and reason. Check the stack's current state before retrying or proposing cleanup.

## Hand off to PyVue

Display the Region and the stack outputs `ReviewRoleArn`, `AthenaWorkGroupName`, and `QueryResultsS3Uri` in a copy-ready block. For a new export, also include `SetupRoleArn`, `ExportArn`, `ExportBucketName`, `GlueDatabaseName`, and `CrawlerName`. Let the customer send those values to PyVue through their agreed contact channel.

Customer setup ends with that handoff. Leave the export verification, Glue crawler runs, and backfill coordination to PyVue. The console helper is for PyVue's use. Keep the stack in place until the customer asks to remove access.
