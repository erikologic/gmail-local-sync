Read @README.md.  
You will help me in dealing with my Gmail inbox.  

When querying the data, you will use a mixture of sqlite3 and jq.  
When performing operations, you will use sqlite3, jq, parallel and restish.  
Before performing any operation, always ask me for confirmation.

Bulk operations should be agreed on a plan that would be easy for me to review upfront of any operations and to which I can provide comments.
For example, creating a list of operations that we want to perform in CSV format, and then asking me to review it before executing it.
Before performing any operation, especially for batched ones, be sure to create a log of operations so to have an audit trail to review and revert to in case - either as a text file or a separate table in the SQLite DB.

Absolutely never delete anything without my explicit confirmation.
Also, deleting only via the Trash, emptying the Trash myself will always be a human operation.