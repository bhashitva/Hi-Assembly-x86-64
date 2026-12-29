# हिंदी में x86-64 असेंबली

[मुख्य पृष्ठ](../README.md) · [स्थापना](SETUP.md) · [उपयोग के उदाहरण](USAGE.md) · [निर्देश और रजिस्टर की सूची](Hindi-x86-64.xlsx)

## Bhash से मशीन कोड तक

[मूल प्रोग्राम](../examples/factorial.bhash) पाँच का क्रमगुणित निकालता है। [संकलन के दौरान बनी असेंबली](../examples/factorial.hasm) में `फलन०:` खोजें। इसी फलन में `सच्चिह्न-गुणा` से गुणा होता है। [मशीन कोड से मिली असेंबली](../examples/factorial.recovered.hasm) में वही निर्देश `रूप २०७२` के साथ दिखता है। प्रोग्राम चलाने पर `१२०` मिलता है।

JDK 17 या नया संस्करण और LLVM 18 के उपकरण स्थापित करें। [Bhash 0.36.0 का कंपाइलर](https://github.com/bhashitva/bhash/releases/tag/bhash-0.36.0) डाउनलोड करें और उसकी JAR फ़ाइल इस रिपॉज़िटरी की मुख्य डायरेक्टरी में रखें। [पूरे निर्देश](PROGRAMS.md#run-the-bhash-showcase) देखें।

~~~sh
python -X utf8 examples/showcase.py --bhash-jar bhash-compiler-0.36.0.jar
~~~

Bhash का `--emit-hasm` विकल्प मशीन कोड बनाने से पहले शीर्षक, लेबल, निर्देश और टिप्पणियाँ सीधे देवनागरी में लिखता है। उदाहरण की स्क्रिप्ट इसी फ़ाइल को पढ़ती है। दोनों फ़ाइलों में `फलन०:` से क्रमगुणित का फलन शुरू होता है। संकलक की फ़ाइल में दोहराव `.खंड२_१:` से शुरू होता है। मशीन कोड से मिली फ़ाइल में उसी स्थान का नाम `स्थान१४६:` है। यह फलन के आरंभ से १४६ बाइट आगे है।

स्क्रिप्ट `build/factorial-demo` में दो चलने योग्य प्रोग्राम बनाती है। पहला Bhash संकलक बनाता है। दूसरा Hi-Assembly उसी `factorial.hasm` से बनाता है और JAR में मौजूद रनटाइम को जोड़ता है। स्क्रिप्ट दोनों को चलाकर जाँचती है कि दोनों `१२०` छापते हैं।

Windows पर असेंबली फ़ाइल से प्रोग्राम बनाने और चलाने के लिए ये आदेश दें।

~~~powershell
python -X utf8 hindi.py build build/factorial-demo/factorial.hasm build/factorial-demo/factorial-rebuilt.exe --bhash-jar bhash-compiler-0.36.0.jar
.\build\factorial-demo\factorial-rebuilt.exe
~~~

Linux पर दोनों आदेशों में `.exe` हटाएँ और प्रोग्राम को `./build/factorial-demo/factorial-rebuilt` से चलाएँ। परिणाम `१२०` होगा।

यदि आपके पास पहले से कोई x86-64 प्रोग्राम है तो `python -X utf8 hindi.py dis application.exe build/sections` चलाएँ। प्रोग्राम के हर निष्पादन योग्य खंड की अलग `.hasm` फ़ाइल बनेगी। इसके लिए Bhash कंपाइलर की ज़रूरत नहीं है।

इस परियोजना में आप देवनागरी में निर्देश लिखकर x86-64 के मशीन कोड की फ़ाइल बना सकते हैं। डिसअसेंबलर उसी मशीन कोड को पढ़कर हिंदी में निर्देश दिखाता है। रजिस्टर के हर अक्षर का नाम अलग लिखा जाता है। जैसे RAX के लिए `आर-ए-एक्स` और RCX के लिए `आर-सी-एक्स`।

## पहले क्या स्थापित करें

Git, 64-बिट Python 3.11 और LLVM स्थापित करें। LLVM में `clang`, `llvm-objcopy` और `llvm-objdump` उपलब्ध होने चाहिए। Python की ज़रूरतों की सूची [requirements.txt](../requirements.txt) में है। नए Intel निर्देशों के लिए [XED की स्थापना](SETUP.md#optional-intel-xed-support) भी करें। परिचय के लिए दिया गया योग का उदाहरण इसके बिना चलता है।

## पहला प्रोग्राम

पावरशेल या टर्मिनल में परियोजना की प्रति बनाएँ और उसी फ़ोल्डर में जाएँ।

~~~sh
git clone https://github.com/bhashitva/Hi-Assembly-x86-64.git
cd Hi-Assembly-x86-64
python -m venv .venv
~~~

Linux पर `. .venv/bin/activate` चलाएँ। Windows PowerShell में नीचे दिए गए आदेशों में `python` की जगह `& .\.venv\Scripts\python.exe` लिख सकते हैं। यदि Linux पर Python 3.11 का नाम `python3.11` है तो वर्चुअल वातावरण बनाते समय उसी का उपयोग करें।

~~~sh
python -m pip install -r requirements.txt
python -X utf8 hindi.py asm sum.hasm sum.bin
python -X utf8 hindi.py dis sum.bin decoded.hasm
python -X utf8 hindi.py asm decoded.hasm rebuilt.bin
python -c "from pathlib import Path; assert Path('sum.bin').read_bytes() == Path('rebuilt.bin').read_bytes()"
~~~

[sum.hasm](../sum.hasm) में एक से पाँच तक की संख्याओं का योग निकालने वाला प्रोग्राम है। इसमें `आर-ए-एक्स` में योग और `आर-सी-एक्स` में गिनती रखी जाती है। `घटाओ` एक घटाता है। किसी निश्चित संख्या को घटाने के लिए `घटाना आर-ए-एक्स, ३` लिखें।

`asm` से बनी `sum.bin` में 23 बाइट का मशीन कोड है। `dis` से बनी `decoded.hasm` को किसी UTF-8 संपादक में खोलें। मशीन कोड में मूल लेबल और टिप्पणियाँ नहीं रहतीं। इस उदाहरण में `चक्र` का नाम `स्थान१४` हो जाता है। अंतिम आदेश दोनों फ़ाइलों की हर बाइट की तुलना करता है। सफल होने पर कोई संदेश नहीं आता।

## अपना निर्देश लिखें

हर पंक्ति में एक निर्देश या लेबल लिखें। पहला संकार्य वह स्थान है जहाँ परिणाम रखा जाएगा। संकार्यों के बीच अल्पविराम लगाएँ। लेबल के अंत में `:` और टिप्पणी की शुरुआत में `;` लगाएँ। संख्याएँ देवनागरी अंकों में लिखें।

~~~asm
; यदि दोनों रजिस्टर बराबर हैं तो सीधे लौटें
तुलना आर-ए-एक्स, आर-बी-एक्स
बराबर-पर-कूदो समान
घटाना आर-ए-एक्स, आर-बी-एक्स
समान:
लौटो
~~~

कोड को `example.hasm` में सहेजकर `python -X utf8 hindi.py asm example.hasm example.bin` चलाएँ। किसी निर्देश का चुना हुआ मशीन रूप देखने के लिए `python -X utf8 hindi.py dis example.bin example-listing.hasm --forms` चलाएँ।

## C से हिंदी फ़ंक्शन बुलाना

[योग का फ़ंक्शन](../examples/sum_to.hasm) अपने पहले तर्क को `आर-सी-एक्स` में लेता है और उत्तर `आर-ए-एक्स` में लौटाता है। [असेंबली आवरण](../examples/sum_to.S) इसे C के लिए `hindi_sum_to` नाम देता है। [C प्रोग्राम](../examples/check.c) चार इनपुट पर परिणाम जाँचता है। [Windows और Linux के लिए पूरे आदेश](USAGE.md#call-hindi-assembly-from-c) देखें।

`hindi.py` मशीन कोड को चलाता नहीं है। इसे किसी प्रोग्राम में इस्तेमाल करने के लिए सही कॉलिंग कन्वेंशन, ऑब्जेक्ट फ़ाइल और लिंकर की ज़रूरत होती है।
