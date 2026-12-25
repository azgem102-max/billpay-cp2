# How my test data follows the PDPL

The Personal Data Protection Law (Royal Decree M/19, changed by M/148) decides how personal data may be used in the Kingdom. The customers in this project are invented, so no real person is at risk here. I handled them as if they were real, because the same steps would have to work on a bank's data.

I read the articles in the official text. Three numbers differ from the course slides, so I give both.

| Point | Article in the law's current text | What I did |
|---|---|---|
| What is personal data | **Article 1(4)**: anything that can identify a person, directly or indirectly. It names the ID number, contact numbers and bank details | I treat five fields as personal: name, national ID, mobile, e-mail and IBAN |
| Purpose | **Article 10**: data is used for the purpose it was collected for, with a short list of exceptions. **Article 5**: a new purpose needs consent. (The slides list purpose limitation as Article 5) | People open an account to do their banking, not to test software. So the suites never see the original values |
| Minimum data | **Article 11(3)**: only what the purpose needs. (The slides list it as Article 7) | 200 customers, not a full copy. The app never loads the national ID or the e-mail |
| Not kept too long | **Articles 11(4) and 18**: destroy the data when it is no longer needed | The raw file is git-ignored. The masking key is never saved. The database is rebuilt at every start |
| Protection | **Article 19**: organisational, administrative and technical measures, also during a transfer | Masking with a random key, tests of the tool itself, and a scan that fails if personal data is in the code or the reports |
| Companies that work for me | **Article 8**: choose a processor that gives enough guarantees, and keep checking it. The responsibility stays with the bank | GitHub runs my pipeline, so with real data it would be a processor. A bank would need a contract and a check first, not only a setting in a file |
| When data leaks | **Article 20**: tell the authority as soon as you know of a leak, and the person too when it can harm them. **Article 24 of the Implementing Regulations** sets the time: within 72 hours of knowing, when the leak can cause harm | The scan is my alarm. It stops the pipeline when raw data is in the code or the reports. With real data I would report a hit in a published report, not quietly delete it |
| Outside the Kingdom | **Article 29**: only for certain purposes, with enough protection there, and with the minimum data. (The slides list it as Article 19) | I cannot choose the country of GitHub's runners, so I treat them as abroad. No real customer data may reach them |

Breaking these rules can cost up to SAR 5 million, and double for a repeat (**Article 36**).

## What masking does not do

- **Masked is not anonymous.** Customer 7 is still customer 7 after masking, so somebody with the bank's own tables could find the person again. **Article 9 of the Implementing Regulations** says that data stops being personal only when nobody can be identified again, and that the bank has to test this and keep testing it. My file does not reach that bar, so with real data I would still treat it as personal data and control who can open it.
- **So masking alone does not settle Article 29.** With real data I would also give customers new numbers, and ask the bank's data protection officer before the file goes to a runner abroad. The other way is a runner inside the Kingdom.
- **The scan has limits.** It cannot read text inside pictures or videos.
- **The masked names have room for 10,000 customers.** A name becomes "Customer" and four digits, and no two customers may get the same one. My 200 fit easily. For a bigger file the tool stops with a message instead of repeating a name, and the format needs more digits.

## What I could not confirm

- In October 2026 the authority asked for comments on changes to the Implementing Regulations. One of them drops the condition of harm, so every leak would have to be reported within 72 hours. I found no final text, so this page follows the regulations as they are published now.
- This is a student's reading of the law, not legal advice.

## Sources

- [Personal Data Protection Law, Bureau of Experts (Arabic, with the M/148 changes)](https://laws.boe.gov.sa/BoeLaws/Laws/LawDetails/b7cfae89-828e-4994-b167-adaa00e37188/1)
- [Implementing Regulations, National Data Governance Platform of SDAIA (Arabic, Articles 9 and 24)](https://dgp.sdaia.gov.sa/wps/portal/pdp/knowledgecenter/details/PDPL2)
- [The changes that are proposed, by the law firm Clyde & Co](https://www.clydeco.com/en/insights/2026/10/sdaia-publishes-draft-amendments-to-the-pdpl)
- [English text on the Ministry of Investment's site](https://misa.gov.sa/app/uploads/2025/08/PersonalDataProtectionLaw.pdf)
