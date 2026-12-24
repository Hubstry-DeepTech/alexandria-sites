import re,html,urllib.request,subprocess
P='''Haskell|1990|https://www.haskell.org/onlinereport/haskell2010/haskellli2.html https://www.haskell.org/definition/
F#|200[1-7]|https://fsharp.org/history/ https://fsharp.org/history/hopl-final/hopl-fsharp.pdf
Erlang|198[4-9]|https://www.erlang.org/course/history.html https://www.erlang.org/faq/academic.html
Bash|1989|https://aosabook.org/en/v1/bash.html https://www.gnu.org/gnu/thegnuproject.html https://tiswww.case.edu/php/chet/bash/bashtop.html
Clojure|200[5-9]|https://clojure.org/about/history https://clojure.org/news/news https://clojure.org/news/2017/10/16/clojure-10-years https://github.com/clojure/clojure/blob/master/changes.md
Kotlin|20(10|11|12)|https://kotlinlang.org/docs/faq.html https://blog.jetbrains.com/kotlin/2011/07/hello-world-2/
Scala|200[34]|https://www.scala-lang.org/old/node/239 https://www.artima.com/articles/the-origins-of-scala
Flutter|201[5-8]|https://developers.googleblog.com/en/flutter-10-googles-portable-ui-toolkit/ https://github.com/flutter/flutter/releases/tag/v0.0.6 https://github.com/flutter/flutter/tags?after=v0.0.10
Vercel Edge|202[0-2]|https://nextjs.org/blog/next-12 https://vercel.com/blog/edge-functions-generally-available
Netlify Functions|201[78]|https://www.netlify.com/blog/2018/03/20/netlifys-aws-lambda-functions-bring-the-backend-to-your-frontend-workflow/
Google Cloud Functions|201[5-8]|https://docs.cloud.google.com/functions/docs/release-notes https://cloud.google.com/blog/products/gcp/google-cloud-functions-serverless-environment-to-build-and-connect-cloud-services_13
TeamCity|2006|https://web.archive.org/web/2007/http://www.jetbrains.com/teamcity/index.html https://web.archive.org/web/2006/http://www.jetbrains.com/company/press/index.html
Bamboo|200[67]|https://web.archive.org/web/2008/http://confluence.atlassian.com/display/BAMBOO/Bamboo+1.0+Release+Notes
Jaeger|201[5-7]|https://web.archive.org/web/2018/https://eng.uber.com/distributed-tracing/
Pascal|19(68|69|70|71)|https://people.inf.ethz.ch/wirth/Miscellaneous/IEEE-Annals.pdf https://www.research-collection.ethz.ch/handle/20.500.11850/68910
Ada|19(80|83)|https://www.adaic.org/advantages/ada-overview/ http://archive.adaic.com/standards/83lrm/html/ada_lrm.html http://archive.adaic.com/standards/83lrm/html/lrm-TOC.html
LaTeX|198[2-6]|https://lamport.azurewebsites.net/pubs/lamport-latex-interview.pdf https://www.latex-project.org/about/ https://lamport.azurewebsites.net/pubs/pubs.html
SQL|197[34]|https://www.ibm.com/history/relational-database https://web.archive.org/web/20070926212100/http://www.almaden.ibm.com/cs/people/chamberlin/sequel-1974.pdf
Verilog|198[345]|https://computerhistory.org/profile/philip-moorby/ https://archive.computerhistory.org/resources/access/text/2013/11/102746653-05-01-acc.pdf
Ket|20(20|21)|https://arxiv.org/abs/2006.00131 https://quantumket.org/ https://gitlab.com/quantum-ket/ket
Simula|196[5-8]|https://portablesimula.github.io/github.io/ https://portablesimula.github.io/github.io/doc/Simula.html https://www.nr.no/en/about/history https://nr.no/en/about-us/history/ https://amturing.acm.org/award_winners/dahl_6917600.cfm https://amturing.acm.org/award_winners/nygaard_5916220.cfm
Forth|19(68|69|70|71)|https://www.forth.com/resources/forth-programming-language/
C|197[1-3]|https://9p.io/who/dmr/chist.html
NetBeans|199[6-9]|https://netbeans.apache.org/front/main/about/history/
Vim|1991|https://www.vim.org/news/news.php
GNU Emacs|198[45]|https://www.gnu.org/software/emacs/history.html
NumPy|200[56]|https://numpy.org/about/
Boost|199[89]|https://www.boost.org/doc/user-guide/boost-history.html https://www.boost.org/doc/user-guide/index.html
OpenSSL|1998|https://openssl.foundation/about/history https://github.com/openssl/openssl/blob/master/CHANGES.md
PyTorch|201[67]|https://pytorch.org/blog/a-year-in/
Scratch|200[37]|https://www.scratchfoundation.org/home https://www.media.mit.edu/projects/scratch/overview/
Java author|Gosling|https://docs.oracle.com/javase/specs/jls/se6/html/j.preface.html
Firebase|201[1-4]|https://firebase.blog/posts/2014/10/firebase-is-joining-google/ https://techcrunch.com/2012/04/12/
MySQL|199[4-6]|https://dev.mysql.com/doc/refman/8.4/en/history.html https://dev.mysql.com/doc/refman/8.4/en/what-is-mysql.html https://mariadb.org/en/ https://mariadb.com/kb/en/
Octave|199[0-4]|https://octave.org/about
Scilab|19(90|94)|https://www.scilab.org/about/company/history https://www.scilab.org/about/scilab-open-source-software
Visual Basic|1991|https://learn.microsoft.com/en-us/shows/visual-studio-toolbox/visual-basic-25th-anniversary https://devblogs.microsoft.com/vbteam/ https://devblogs.microsoft.com/vbteam/happy-25th-birthday-vb/ https://news.microsoft.com/2001/05/21/visual-basic-10th-anniversary/ https://amturing.acm.org/
ABAP|198[0-9]|https://help.sap.com/doc/abapdocu_750_index_htm/7.50/en-US/abennews-20.htm https://help.sap.com/doc/abapdocu_752_index_htm/7.52/en-US/abenabap_history.htm
LabVIEW|1986|https://www.ni.com/en/about-ni.html https://www.ni.com/en/shop/labview.html https://www.ni.com/en/about-ni/our-history.html
PL/SQL|199[012]|https://docs.oracle.com/en/database/oracle/oracle-database/19/cncpt/introduction-to-oracle-database.html https://docs.oracle.com/en/database/oracle/oracle-database/21/cncpt/introduction-to-oracle-database.html
Apex|200[67]|https://www.salesforce.com/news/stories/the-history-of-salesforce/ https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=1108524
Objective-C|198[1-6]|https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/ObjectiveC/Introduction/introObjectiveC.html https://www.computerhistory.org/collections/catalog/102738225
Dart autor|Kasper|https://web.archive.org/web/2012/http://googlecode.blogspot.com/2011/10/dart-language-for-structured-web.html
WebStorm|2010|https://www.jetbrains.com/help/webstorm/meet-webstorm.html https://blog.jetbrains.com/webstorm/2020/05/10-years-of-webstorm/
PyCharm|2010|https://www.jetbrains.com/pycharm/download/other/ https://pypi.org/project/pycharm/
Deno|Cloudflare|https://deno.com/ https://deno.com/blog/deno-joins-cloudflare
RedwoodJS|20(19|20)|https://community.redwoodjs.com/t/redwood-announcement/ https://tom.preston-werner.com/ https://github.com/redwoodjs/graphql
React Foundation|Foundation|https://react.foundation/
Assembly|194[79]|https://www.computer.org/profiles/david-wheeler https://www.cl.cam.ac.uk/events/EDSAC99/history.html https://www.computer.org/profiles/kathleen-booth
Perl|Raku Foundation|https://www.perlfoundation.org/
Redis empresa|Redis Ltd|https://redis.io/legal/licenses/ https://redis.io/about/
Astro|Cloudflare|https://astro.build/blog/joining-cloudflare/
Neon|Databricks|https://neon.com/about-us'''
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AlexandriaFontes/1.0'}
for l in P.split('\n'):
    n,rx,us=l.split('|') if l.count('|')==2 else (l.split('|')[0],'|'.join(l.split('|')[1:-1]),l.split('|')[-1])
    for u in us.split():
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25) as r:b=r.read(5000000);f=r.geturl()
            t=subprocess.run(['pdftotext','-','-'],input=b,capture_output=True).stdout.decode('utf8','replace') if b[:4]==b'%PDF' else html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'(?is)<(script|style).*?</\1>',' ',b.decode('utf8','replace'))))
            t=re.sub(r'\s+',' ',t);k=0;last=-999;print('@@',n,'-',u,'' if f==u else '-> '+f[:90])
            for m in re.finditer(rx,t):
                if m.start()-last<140:continue
                last=m.start();print('@@     >',t[max(0,m.start()-130):m.end()+130]);k+=1
                if k>=5:break
            if not k:print('@@     (nada)',len(t))
        except Exception as e:print('@@',n,'X',u,repr(e)[:60])
