# Conversion rules
Fixed before the confirmation set was opened, from structure and from two runs of applications that belong to the development set (nf-core chipseq and fetchngs).

**All sources.** One WfFormat file per application. Runtime = wall time of the task. A file produced by one task and read by another is an edge with its size; a file read but not produced is an entry file; a produced file that nobody reads is an exit file. An unknown size is counted and set to 0. A failed conversion counts as a missing application.

**nf-core (public bucket nf-core-awsmegatests).**
- Tasks: work folders whose `.exitcode` is 0 and whose `.command.trace` has `realtime`. Failed or aborted attempts are dropped.
- Inputs: every `ln -s` line of `.command.run`, including those behind `mkdir -p` (an earlier structural count had missed these). A linked folder stands for all files below it.
- A file staged from another task folder is an edge from that task, as in WfInstances. If it is itself a staged-in link, its size is the size of the original file.
- Files staged from anywhere else (reference data, published results, files collected by Nextflow) are entry files. Their size comes from the bucket listing.
- Outputs: files that match the patterns under `### outputs:`. Undeclared intermediates and staged-in inputs are not outputs. Links created by the script hold 0 bytes.

**CWLProv (Zenodo 2632836, 2838898).** Tasks are the ProcessRun activities. The producer of an input is the task that generated that exact entity; if none, the first task that generated the same content. Secondary files (indexes) are included. Sizes come from the `data/` folder.

**Workflow Run RO-Crate (Zenodo 7911906).** Tasks are the actions controlled by a workflow step. Files are matched by identifier.

**SeBS-Flow (Zenodo 14907321).** Runtime = end - start of each function. ML: the training set is the upload of `generate`. Video: the frames of each `analyse` are its download minus the two model files, which are entry files. The final JSON payload has no recorded size (0).

**TaskVine (Zenodo 12583626).** Runtime = `time_worker_end` - `time_worker_start`; edge sizes from `cache-update`.

## Known before the lock: taskvine-dv3 cannot be converted
While the converter was being tested, true/false checks showed that `time_worker_start` is 0 for all 17,523 tasks of this run. This TaskVine version does not report when a function call starts, so the log holds no task runtime. In addition, the first recorded size of every temporary file is the same placeholder value.

PREREG.md states that every selected application has "a runtime for every task". For taskvine-dv3 this is wrong: the earlier structural check only tested that the field exists. No substitute runtime is used. The converter rejects the log, and by the rule in PREREG.md section 3 the application **counts as missing and is not replaced**. Consequences:
- 17 of 18 applications can be analysed. The P1 criterion stays at 5 applications.
- Power of P2 for 17 applications, computed on the development set: 0.962 (18 applications: 0.968).
- Two non-biomedical applications remain (sebs-ml and sebs-vid, 3 and 4 tasks), so conclusions are essentially limited to biomedical workflows.

The same checks (runtimes not all equal, none above 30 days, edge sizes not all equal) found no such problem in the other 17 applications or the three sensitivity applications.
