escalate the unexplained process chain.

on win-lab-01 the same account appears in both events. the first record contains `-EncodedCommand`, which matches the rule. the second names `powershell.exe` as the parent of `cmd.exe`, which checks account information.

encoding can be legitimate. the linked activity and missing change record justify a review. the logs alone do not establish compromise.

**example note**

on win-lab-01, LAB\student started powershell with an encoded argument. thirty seconds later it launched cmd.exe. no matching maintenance is scheduled. escalate for verification of the script and user activity.
