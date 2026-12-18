# Reconciling corrected hospital stays

[Interactive results](https://suraj0923.github.io/azure-healthcare-pipeline/) · [Dashboard source](docs/index.html)

```mermaid
flowchart TD
    Batch --> Bronze --> Validation --> Silver --> Gold
```

Five synthetic input records contain a corrected stay and an invalid duration. The latest revision changes North from four to six bed days. South retains seven. One key fails validation.

    python3 pipeline.py

The local reference runner executes transform.sql in SQLite. It recreates a full snapshot each run. The latest revision wins. A tie at that revision quarantines the key. Exceptions count keys, not rows. Missing IDs share a partition. Use typed integer inputs.

## Azure deployment template

1. Create a dedicated ADLS directory ending in /portfolio-demo. Place batch.json and transform.sql under input/.
2. Grant the Databricks compute identity access to that directory. Import notebook.py as /Shared/portfolio-demo.
3. Configure the DemoDatabricks linked service in Azure Data Factory. Import the pipeline definition in adf.json and pass the abfss URI of the directory as root.
4. Run once and compare gold and exceptions with report.json. Run again to check repeatability.

The notebook overwrites four Delta snapshots in that directory. Use only disposable demo storage. Each layer commits independently. Azure compute can incur charges. Cloud execution requires separate provisioning.

## Verification and container

Run `python3 -m unittest` in the project environment. Build the aggregate dashboard with `docker build -t portfolio-demo .` and start it with `docker run --rm -p 127.0.0.1:8080:8080 portfolio-demo`. Open http://localhost:8080. The image serves a browser application and aggregate snapshots. Regenerating analysis files does not automatically refresh the embedded data.

## Incremental replay benchmark

Run `python3 incremental.py` with Python 3.11+ and SQLite 3.37+. This second scenario uses 100,000 synthetic stays and 10,000 corrections. An indexed upsert ignores stale events and exact retries. An invalid row or conflicting current revision rolls back the batch. Fix the input and replay. [Benchmark](benchmark.json) records local in-memory elapsed seconds, not cloud throughput. Unlike the snapshot example, this path rejects entire malformed batches.

For a comparable Azure measurement, record elapsed cluster hours, billed compute units and storage transactions separately. Apply the actual region and contract prices. No Azure benchmark or incurred cost is claimed.

For the separate Delta merge demo, place clean JSON arrays in changes/ and import delta_incremental.py with the same root parameter. Use one writer. Conflicting versions or invalid inputs stop the run before merge. Correct the source before replay. The demo re-reads the change directory and updates only newer target rows.

## Does the SQL behave the same in Spark?

With Java 17, Python 3.11 and pyspark 3.5.5, run `python spark_check.py`. Two fixtures check exact parity of site totals and rejection counts between local Spark and SQLite, including null stays and conflicting revisions. The CI job exercises local Spark only. It does not provision Azure.
