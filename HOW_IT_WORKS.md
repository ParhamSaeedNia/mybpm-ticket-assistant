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
3. اگر پیام فقط سلام، تشکر، یا سؤال دربارهٔ خود دستیار باشد، یا شباهت متن مشتری به‌تنهایی با سوابق کمتر از `0.66` باشد، پیش‌نویس نوشته نمی‌شود. پاسخ ثابت این است که متن شبیه درخواست‌های قبلی نیست. در این مجموعه، سلام‌ها نزدیک `0.60` و درخواست کوتاه واقعی نزدیک `0.70` می‌نشینند.
4. در غیر این صورت جستجو دو فهرست می‌سازد. جستجوی واژه‌ای BM25 واژه‌های دقیق را می‌گیرد. جستجوی برداری همان مسئله را با جمله‌بندی دیگر پیدا می‌کند. از هر فهرست ۴۰ مورد اول برداشته می‌شود و با ترکیب رتبهٔ معکوس (RRF، ثابت ۶۰) ادغام می‌شوند. اگر واژه‌های موضوع هم‌پوشانی داشته باشند، امتیاز تا ۳۵٪ بیشتر می‌شود. پنج تیکت برنده برمی‌گردند. عددی که صفحه به‌صورت درصد نشان می‌دهد شباهت کسینوسی همان تیکت با موضوع به‌اضافهٔ متن مشتری است، نه امتیاز ترکیب رتبه.
5. همین پنج نمونه، با پاسخ واقعی کارشناس، به `gemma3:12b` داده می‌شوند. دما `0.2` است و طول پاسخ حدود ۲۸۰ توکن محدود شده. دستور مدل این است: فقط یک پاسخ فارسی بنویس، لحن نمونه‌ها را حفظ کن، شماره پایانه، تلفن، ایمیل، شبا یا شناسه‌ای را که در نمونه‌ها نیست نساز، مدرک یا اسکرین‌شات را فقط وقتی بخواه که در نمونه‌ها آمده، و اگر نمونه‌ها راه‌حل واحدی ندارند فقط بخش مشترک را بنویس.
6. اگر هیچ نمونهٔ مشابهی نماند، به‌جای مدل یک جملهٔ ثابت می‌آید: نمونه پیدا نشد و تیکت را دستی بررسی کنید.

اگر فهرست ساخته نشده باشد، سرور با خطای ۵۰۳ بالا می‌آید. اگر Ollama در دسترس نباشد یا مدل نصب نباشد، `POST /recommend` خطای ۵۰۲ می‌دهد. هنگام بالا آمدن سرور، اگر نام مدل داخل `index_meta.json` با مدل تنظیم‌شده یکی نباشد، جستجو عمداً متوقف می‌شود تا بردارهای مدل قبلی با مدل جدید قاطی نشوند.

## برچسب اطمینان

برچسب از شباهت کسینوسی نزدیک‌ترین تیکت می‌آید. در این مجموعه، درخواست یکسان نزدیک `0.80` است و ارتباط سست نزدیک `0.65`. به همین خاطر آستانه‌ها از مقیاس عمومی تنگ‌ترند.

| برچسب | نزدیک‌ترین مورد | نتیجه |
| --- | --- | --- |
| زیاد (`high`) | `0.78` یا بیشتر | پیش‌نویس از یک درخواست خیلی شبیه |
| متوسط (`medium`) | از `0.70` تا زیر `0.78` | پیش‌نویس از یک درخواست مرتبط |
| کم (`low`) | زیر `0.70` | پیش‌نویس محافظه‌کارانه، یا توقف اگر پیام بی‌ربط باشد |

در حالت کم، به مدل گفته می‌شود چیزی را قطعی نگوید.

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

به‌طور پیش‌فرض ۱۰۰ تیکت با بذر تصادفی ۱۷ انتخاب می‌شود. برای هر کدام، خودش از جستجو کنار گذاشته می‌شود. خروجی می‌گوید میانگین شباهت نزدیک‌ترین همسایه چقدر است، چند تیکت یک مورد با شباهت `0.80` یا بیشتر دارند، و چند بار آن مورد در پنج نتیجهٔ اول بوده است. در پایان یک پیش‌نویس نمونه چاپ می‌شود کنار پاسخ واقعی کارشناس.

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
3. A greeting, a thank-you, or a question about the assistant itself, or a customer message whose similarity to the library is below `0.66`, gets no draft. The fixed reply says the text does not look like earlier support requests. On this corpus, greetings sit near `0.60` and real short requests near `0.70`.
4. Otherwise search builds two lists. BM25 keyword search catches exact words. Vector search catches the same problem in different wording. The top 40 of each list are merged with reciprocal rank fusion (constant 60). Subject-word overlap can raise a score by up to 35%. Five tickets are returned. The percentage on the page is the cosine similarity of that ticket to the subject plus the customer message, which is separate from the fusion score used to rank them.
5. Those five cases, including the real expert replies, go to `gemma3:12b`. Temperature is `0.2` and the reply is capped at about 280 tokens. The instruction is: write one Persian reply, keep the experts' tone, do not invent a terminal number, phone, email, IBAN, or id that is not in the samples, ask for a document or screenshot only when the samples did, and if the samples disagree write only the shared part.
6. If no similar ticket remains, a fixed sentence is returned instead of a model draft: no similar case was found; review the ticket by hand.

If the index has not been built, the server starts with a 503. If Ollama is down or a model is missing, `POST /recommend` returns 502. At startup, search stops on purpose when `index_meta.json` names a different embedding model than the one configured, so vectors from the old model are not compared with the new one.

## Confidence

The label is the cosine similarity of the closest ticket. On this corpus the same request sits near `0.80` and a loose match near `0.65`, so the bands are tighter than a generic scale.

| Label | Closest match | Result |
| --- | --- | --- |
| High | `0.78` or above | Draft from a very similar past request |
| Medium | `0.70` up to but not including `0.78` | Draft from a related request |
| Low | Below `0.70` | A cautious draft, or a stop when the message is off-topic |

On low confidence the model is told not to state anything as certain.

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
