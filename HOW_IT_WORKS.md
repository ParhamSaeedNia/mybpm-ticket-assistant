# دستیار تیکت MYBPM

این برنامه برای کارشناس پشتیبانی درگاه پرداخت و کارتخوان است. کارشناس موضوع و متن مشتری را می‌دهد. برنامه در سوابق دنبال تیکت‌های مشابه می‌گردد و با مدل محلی Gemma 3 12B یک پاسخ فارسی پیشنهاد می‌کند. کارشناس پیش‌نویس و تیکت‌های مشابهِ استفاده‌شده را می‌بیند و خودش پاسخ را برای مشتری می‌فرستد.

برنامه متن تیکت را به‌صورت محلی پردازش می‌کند. صفحهٔ بازبینی روی `127.0.0.1:8000` است و Ollama روی `127.0.0.1:11434`. فایل خروجی MYBPM، پایگاه داده و فایل‌های فهرست در `data/` در گیت ثبت شده‌اند. گیت فایل‌های جدید این پوشه را به‌طور پیش‌فرض نادیده می‌گیرد.

اعداد زیر از فهرست فعلی همین ماشین است: `data/tickets.sqlite` و `data/index_meta.json`.

| | تعداد |
| --- | ---: |
| ردیف در خروجی | ۱۰٬۱۲۶ |
| حذف‌شده پیش از ذخیره به دلیل نداشتن پاسخ کارشناس | ۸۸ |
| ذخیره‌شده در پایگاه | ۱۰٬۰۳۸ |
| قابل جستجو | ۹٬۷۶۶ |
| داخل پایگاه، بیرون از جستجو | ۲۷۲ |
| پاسخ بی‌معنی کارشناس | ۲۶۳ |
| تیکت آزمایشی | ۹ |
| طول هر بردار | ۱۰۲۴ عدد |

## دو مرحله

### ۱. ساخت فهرست، یک بار

```bash
python -m app.ingest
```

`data/MYBPM_TICKETING.json` خوانده می‌شود. هر رکورد این فیلدها را دارد: `TICKETING_ID`، `SUBJECT_NAME`، و `DESCRIPTION`. توضیح با نشانگرهای `CUSTOMER_TICKET:` و `EXPERT_RESPONSE:` به متن مشتری و پاسخ کارشناس تقسیم می‌شود. اگر در یک تیکت چند بخش باشد، بخش‌های تکراری حذف می‌شوند و بقیه به هم می‌چسبند.

ردیف‌هایی که بخش `EXPERT_RESPONSE` ندارند یا پاسخ کارشناس در آن‌ها خالی است، پیش از ذخیره و ساخت فهرست حذف می‌شوند. بقیهٔ ردیف‌ها در `data/tickets.sqlite` ذخیره می‌شوند. ردیفی که متن مشتری ندارد، پاسخش بی‌معنی است یا متنش آزمایشی است، با `searchable = 0` ذخیره می‌شود.

پاسخ بی‌معنی یعنی حروف پاسخ کمتر از ۸ تا باشد، یا بیش از دو حرف متفاوت نداشته باشد، یا یک حرف دست‌کم ۶۰٪ حروف را گرفته باشد. تیکت آزمایشی یعنی واژه‌هایش از مجموعهٔ «تست / test / testing / fortest / آزمایشی» باشند، یا این واژه‌ها دست‌کم نیمی از یک متن کوتاه (حداکثر ۸ واژه) را تشکیل دهند.

برای هر تیکت قابل جستجو، موضوع و متن مشتری به مدل `qwen3-embedding:0.6b` داده می‌شود. خروجی یک بردار ۱۰۲۴تایی است. بردارها در `data/embeddings.npy` و شناسهٔ تیکت‌ها در `data/embedding_ids.npy` ذخیره می‌شوند. `data/index_meta.json` نام مدل، تعداد بردار و طول بردار را نگه می‌دارد. اگر ریشهٔ فایل JSON فهرست نباشد، `ingest` خطای `TypeError` می‌دهد.

این مرحله را وقتی خروجی تازه آمده دوباره اجرا کنید.

### ۲. پیشنهاد برای یک تیکت

صفحه:

```bash
uvicorn app.api:app --host 127.0.0.1 --port 8000
```

یا خط فرمان:

```bash
python -m app.recommend "موضوع" "متن مشتری"
```

`POST /recommend` بدنهٔ `subject` و `customer_message` می‌گیرد و `suggested_response`، `confidence` (`high` / `medium` / `low`) و `similar_tickets` برمی‌گرداند.

مسیر هر درخواست:

1. متن تمیز می‌شود: خط جدید یکدست، نویسهٔ نامرئی حذف، و تفاوت املای عربی و فارسی (`ي`/`ی`، `ك`/`ک`، `ة`/`ه`) برای جستجو یکسان می‌شود.
2. اگر متن مشتری خالی باشد، درخواست رد می‌شود.
3. اگر پیام صرفاً احوال‌پرسی باشد یا شباهت متن مشتری به سوابق کمتر از `0.66` باشد، پاسخ پیشنهادی با اطمینان کم از مشتری جزئیات بیشتری می‌خواهد.
4. جستجو ۴۰ نتیجهٔ اول BM25 و ۴۰ نتیجهٔ اول جستجوی برداری را با ترکیب رتبهٔ معکوس و امتیاز هم‌پوشانی موضوع ادغام می‌کند. شکل فارسی، عربی و لاتین رقم‌ها در جستجوی واژه‌ای یکسان است. برای خطاهای دارای کد، فقط مواردی با کد مشترک انتخاب می‌شوند.
5. برنامه پرسش‌های تکراری را کنار می‌گذارد و تا ۱۰ مورد برتر را بر اساس رتبه، شباهت پرسش و توافق پاسخ‌ها مرتب می‌کند. وقتی شباهت بالاست، فقط موارد نزدیک را نشان می‌دهد. اگر پاسخ مربوط به وضعیت یک پرونده باشد، پرسش مشابه همچنان برای بازبینی نمایش داده می‌شود. این پاسخ در امتیاز توافق جستجو نقشی ندارد. در صورت تشخیص ارسال اطلاعات با ایمیل، فقط پیشنهاد بررسی ایمیل برای پیش‌نویس استفاده می‌شود. درصد روی صفحه شباهت کسینوسی پرسش‌هاست.
6. برای پیش‌نویس، فقط نمونه‌های با شباهت دست‌کم `0.70` بررسی می‌شوند. شماره یا نشانی باید در دست‌کم دو پاسخ و بیش از نیمی از پاسخ‌های منتخب آمده باشد. مدل می‌تواند کد خطای مشتری را در جایگاه کد خطا تکرار کند. در صورت نبود نمونهٔ کافی برای تولید پاسخ یا رد شدن متن در بررسی نهایی، برنامه پیش‌نویسی برای درخواست توضیح بیشتر ارائه می‌کند.

اگر فهرست ساخته نشده باشد، سرور با خطای ۵۰۳ بالا می‌آید. اگر Ollama در دسترس نباشد یا مدل نصب نباشد، `POST /recommend` خطای ۵۰۲ می‌دهد. هنگام بالا آمدن سرور، اگر نام مدل داخل `index_meta.json` با مدل تنظیم‌شده یکی نباشد، جستجو عمداً متوقف می‌شود تا بردارهای مدل قبلی با مدل جدید قاطی نشوند.

## برچسب اطمینان

اطمینان زیاد به شباهت حداقل `0.78` در نتیجهٔ اول و توافق حداقل دو پاسخ دیگر نیاز دارد. اطمینان متوسط به توافق حداقل یک پاسخ دیگر نیاز دارد. در هر دو حالت بیشتر نمونه‌های منتخب باید با پاسخ اول همخوان باشند. در صورت اختلاف اطلاعات تماس، نبود اکثریت یا شواهد ضعیف، برچسب کم نمایش داده می‌شود. کارشناس باید پیش‌نویس را بررسی کند.

## هر فایل چه می‌کند

| فایل | کی اجرا می‌شود | کار |
| --- | --- | --- |
| `app/templates/index.html` | هر درخواست از صفحه | صفحهٔ فارسی و راست‌به‌چپ. موضوع و متن را به `/recommend` می‌فرستد و پیش‌نویس، اطمینان و تیکت‌های مشابه را نشان می‌دهد. |
| `app/api.py` | هر درخواست از صفحه | سرور محلی. موقع شروع فهرست را در حافظه بار می‌کند. صفحه و `POST /recommend` را سرو می‌کند. |
| `app/recommend.py` | هر پیشنهاد | تصمیم می‌گیرد پیش‌نویس نوشته شود یا نه، جستجو را صدا می‌زند، اطمینان را تعیین می‌کند و دستور Gemma را می‌سازد. ورودی خط فرمان هم همین‌جاست. |
| `app/index.py` | هر پیشنهاد | بردارها و متن‌های قابل جستجو را بار می‌کند و جستجوی واژه‌ای به‌اضافهٔ معنایی را اجرا می‌کند. فهرست بعد از اولین بار در حافظه می‌ماند. |
| `app/ollama_client.py` | ساخت فهرست و هر پیشنهاد | با Ollama حرف می‌زند. `qwen3-embedding:0.6b` بردار می‌سازد و `gemma3:12b` پیش‌نویس را می‌نویسد. اگر یک دستهٔ بردار خطا بدهد، دسته نصف می‌شود و دوباره تلاش می‌شود. |
| `app/ingest.py` | وقتی خروجی عوض شده | JSON را می‌خواند، ردیف‌ها را تمیز می‌کند، SQLite و فایل‌های بردار را می‌نویسد. |
| `app/store.py` | ساخت فهرست و بار شدن جستجو | جدول `tickets` را می‌سازد و ردیف‌های قابل جستجو را می‌خواند. |
| `app/textutil.py` | ساخت فهرست و هر پیشنهاد | نرمال‌سازی فارسی، جدا کردن متن مشتری از پاسخ کارشناس، و تشخیص سلام، پاسخ بی‌معنی و تیکت آزمایشی. |
| `app/config.py` | همیشه | مسیر فایل‌ها، نام مدل‌ها و آستانه‌های شباهت. نام مدل و آدرس Ollama را می‌شود با متغیر محیط عوض کرد. |
| `app/evidence.py` | هر پیشنهاد | مقایسهٔ پاسخ‌ها و بررسی شماره‌ها و نشانی‌های پیشنهادی. |
| `app/eval.py` | بررسی کیفیت | برای یک نمونه از تیکت‌ها، پاسخ خود همان تیکت را پنهان می‌کند و می‌سنجد آیا مورد نزدیک (کسینوس `0.80` یا بیشتر) هنوز بین پنج نتیجه هست یا نه. بعد برای یک نمونهٔ Held-out یک پیش‌نویس می‌سازد تا با پاسخ واقعی کارشناس مقایسه شود. |
| `app/__init__.py` | همیشه | پوشه را بستهٔ پایتون می‌کند. فقط یک خط توضیح است. |

## داخل `data/`

| فایل | محتوا |
| --- | --- |
| `MYBPM_TICKETING.json` | خروجی MYBPM. جستجو مستقیم روی این فایل انجام نمی‌شود. |
| `tickets.sqlite` | ۱۰٬۰۳۸ ردیف دارای پاسخ کارشناس. ستون‌ها شامل شناسه، موضوع، متن مشتری، پاسخ کارشناس، قابل‌جستجو بودن و دلیل کنار گذاشتن از جستجو هستند. |
| `embeddings.npy` | ۹٬۷۶۶ بردار ۱۰۲۴تایی، یکی برای هر تیکت قابل جستجو. |
| `embedding_ids.npy` | شناسهٔ تیکت هر بردار، هم‌ردیف با فایل بردارها. |
| `index_meta.json` | مدل `qwen3-embedding:0.6b`، تعداد ۹٬۷۶۶، طول ۱۰۲۴. |

## بررسی کیفیت

```bash
python -m app.eval
```

به‌طور پیش‌فرض ۱۰۰ تیکت با بذر تصادفی ۱۷ انتخاب می‌شود. برای هر کدام، خودش از جستجو کنار گذاشته می‌شود. خروجی می‌گوید میانگین شباهت نزدیک‌ترین همسایه چقدر است، چند تیکت یک مورد با شباهت `0.80` یا بیشتر دارند، و چند بار آن مورد در پنج نتیجهٔ اول بوده است. در پایان یک پیش‌نویس نمونه چاپ می‌شود کنار پاسخ واقعی کارشناس. با گزینهٔ `--drafts 20` برنامه به‌جای چاپ نمونه، شماره‌های بلند و نشانی‌های ۲۰ پیش‌نویس را با پاسخ‌های واقعی مقایسه می‌کند.

---

# MYBPM ticket assistant

This is a local helper for experts who answer payment-gateway and card-reader tickets. The expert supplies a subject and the customer message. The program finds similar historical tickets and asks the local Gemma 3 12B model for a Persian draft. The expert reads the draft and the tickets it was based on, then sends the reply.

The app processes ticket text locally. The review page is at `127.0.0.1:8000`. Ollama is at `127.0.0.1:11434`. Git tracks the MYBPM export, database, and search index in `data/` and ignores new files in that directory by default.

Counts below are from the index on this machine (`data/tickets.sqlite`, `data/index_meta.json`).

| | Count |
| --- | ---: |
| Rows in the export | 10,126 |
| Skipped before import because they have no expert response | 88 |
| Stored in SQLite | 10,038 |
| Searchable | 9,766 |
| Stored, left out of search | 272 |
| Garbage expert replies | 263 |
| Test tickets | 9 |
| Numbers in each vector | 1,024 |

## Two phases

### 1. Build the index once

```bash
python -m app.ingest
```

`data/MYBPM_TICKETING.json` is a list of records with `TICKETING_ID`, `SUBJECT_NAME`, and `DESCRIPTION`. The description is split on `CUSTOMER_TICKET:` and `EXPERT_RESPONSE:`. Repeated parts of the same ticket are dropped and the rest are joined.

Ingestion skips rows with a missing or blank `EXPERT_RESPONSE` before storing tickets or building the index. It stores the remaining rows in `data/tickets.sqlite`. Stored rows with no customer text, a garbage reply, or test wording have `searchable = 0` and are skipped by search.

A garbage reply has fewer than 8 letters, no more than two distinct letters, or one letter covering at least 60% of the letters. A test ticket is made only of `تست` / `test` / `testing` / `fortest` / `آزمایشی`, or those words are at least half of a short text (8 tokens or fewer).

Each searchable subject plus customer message is sent to `qwen3-embedding:0.6b`. The result is a 1,024-number vector. Vectors go to `data/embeddings.npy`, ticket ids to `data/embedding_ids.npy`, and the model name, count, and dimension to `data/index_meta.json`. If the JSON root is not a list, ingest raises `TypeError`.

Run this again when a new export arrives.

### 2. Suggest a reply for one ticket

Page:

```bash
uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Command line:

```bash
python -m app.recommend "subject" "customer message"
```

`POST /recommend` takes `subject` and `customer_message` and returns `suggested_response`, `confidence` (`high`, `medium`, or `low`), and `similar_tickets`.

Path of one request:

1. Text is cleaned: newlines are normalized, invisible characters are removed, and Arabic/Persian spelling variants (`ي`/`ی`, `ك`/`ک`, `ة`/`ه`) are folded so the same word matches.
2. An empty customer message is rejected.
3. Greetings and messages with a message-only cosine below `0.66` receive a low-confidence draft asking for clarification.
4. Search combines the top 40 BM25 and vector results using reciprocal rank fusion and subject overlap. Keyword matching treats Persian, Arabic and Latin digits alike. If the query includes an explicit error code, candidates must share a code.
5. Search removes duplicate questions and reranks up to ten candidates using their original rank, cosine similarity and agreement among expert replies. When the best cosine reaches `0.78`, the API keeps cases within `0.10` of it and any other cases scoring at least `0.78`. It returns up to five cases for review. A past account update can appear in the results. Its text is excluded from ranking votes and drafting. When the reply describes information delivered by email, the draft can use a suggestion to check email. Each displayed score is the question's cosine similarity.
6. Only cases scoring at least `0.70` qualify for drafting. A number or address must appear in at least two qualifying replies and a strict majority of them. Examples with unsupported contact details are omitted from the prompt. A customer error code may be repeated as an error code. When no examples qualify or the draft fails the detail or case-update checks, the expert receives a low-confidence clarification draft.

If the index has not been built, the server starts with a 503. If Ollama is down or a model is missing, `POST /recommend` returns 502. At startup, search stops on purpose when `index_meta.json` names a different embedding model than the one configured, so vectors from the old model are not compared with the new one.

## Confidence

The assistant estimates agreement from shared answer words and contact details. High and medium confidence require a majority of qualifying examples to agree with the first qualifying answer. Conflicting contact details trigger low confidence.

| Label | Evidence |
| --- | --- |
| High | First qualifying match scores at least `0.78` and at least two others agree |
| Medium | At least one other answer agrees and the high threshold is unmet |
| Low | Weak matches, conflicting contact details, insufficient agreement or a fallback draft |

## What each file does

| File | When it runs | Job |
| --- | --- | --- |
| `app/templates/index.html` | Every page request | Persian, right-to-left review page. Posts the subject and message to `/recommend` and shows the draft, confidence, and similar tickets. |
| `app/api.py` | Every page request | Local server. Loads the index into memory at startup. Serves the page and `POST /recommend`. |
| `app/recommend.py` | Every suggestion | Decides whether to draft, calls search, sets confidence, and builds Gemma's instruction. Also the command-line entry. |
| `app/index.py` | Every suggestion | Loads the vectors and searchable text and runs keyword plus meaning search. The index stays in memory after the first load. |
| `app/ollama_client.py` | Index build and every suggestion | Talks to Ollama. `qwen3-embedding:0.6b` builds vectors and `gemma3:12b` writes the draft. A failed embedding batch is split in half and retried. |
| `app/ingest.py` | When the export changes | Reads the JSON, cleans rows, and writes SQLite plus the vector files. |
| `app/store.py` | Index build and search load | Creates the `tickets` table and reads the searchable rows. |
| `app/textutil.py` | Index build and every suggestion | Persian normalization, splitting customer text from expert replies, and detecting greetings, garbage replies, and test tickets. |
| `app/config.py` | Always | File paths, model names, and similarity cutoffs. Model names and the Ollama address can be overridden with environment variables. |
| `app/evidence.py` | Every suggestion | Compares expert answers and checks numbers and addresses in the draft. |
| `app/eval.py` | Quality check | Hides each sampled ticket's own reply and measures whether a close case (cosine `0.80` or higher) is still in the top five. Then drafts one held-out example to compare with the real expert reply. |
| `app/__init__.py` | Always | Marks the folder as a Python package. One description line. |

## Inside `data/`

| File | Contents |
| --- | --- |
| `MYBPM_TICKETING.json` | The MYBPM export. Search does not read this file directly. |
| `tickets.sqlite` | 10,038 rows with an expert reply. Includes id, subject, customer text, expert reply, searchable flag, and search exclusion reason. |
| `embeddings.npy` | 9,766 vectors of 1,024 numbers, one per searchable ticket. |
| `embedding_ids.npy` | Ticket id for each vector, in the same order as the vector file. |
| `index_meta.json` | Model `qwen3-embedding:0.6b`, count 9,766, dimension 1,024. |

## Quality check

```bash
python -m app.eval
```

By default this samples 100 tickets with random seed 17. Each ticket is excluded from its own search. The report prints the nearest-neighbor similarity, how many tickets have a case at cosine `0.80` or higher, and how often that case appears in the top five. It then prints one sample draft next to the real expert reply.
