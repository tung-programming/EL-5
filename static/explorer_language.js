/* Generate spoken maths from the live tree; node IDs and navigation stay stable. */
(function (root) {
  const hi = {
    equation:"समीकरण", left_side:"बायाँ पक्ष", right_side:"दायाँ पक्ष", coefficient:"गुणांक", variable:"चर", constant:"अचर पद", operator:"संक्रिया", group:"कोष्ठक", group_multiplier:"बाहरी गुणक", power:"घात", base:"आधार", exponent:"घातांक", fraction:"भिन्न", numerator:"अंश", denominator:"हर", number:"संख्या",
    Equation:"बराबर", Add:"जोड़", Sub:"घटाव", Mul:"गुणा", Div:"भाग", Pow:"घात", Neg:"ऋणात्मक", Group:"कोष्ठक", x:"एक्स",
    phrase:{Equation:"{a} बराबर {b}",Add:"{a} जोड़ {b}",Sub:"{a} घटा {b}",Mul:"{a} गुणा {b}",Div:"{a} बटा {b}",Pow:"{a} की घात {b}",Neg:"ऋणात्मक {a}",Group:"कोष्ठक शुरू {a} कोष्ठक समाप्त"},
    context:(part,parent,i,total)=>parent ? part+"। "+parent+" के "+total+" भागों में से भाग "+i+"।" : "यह पूरा समीकरण है।",
    open:"समीकरण अन्वेषक।", keys:"भाषा बदलने के लिए E अंग्रेज़ी, H हिन्दी, K कन्नड़ दबाएँ।", leaf:"इस भाग के अंदर कोई और भाग नहीं है।",
    bounds:["यह पूरा समीकरण है।","यह पहला भाग है।","यह अंतिम भाग है।","यह इस स्तर का एकमात्र भाग है।","आप पूरे समीकरण पर हैं।","अन्वेषक बंद हुआ।"],
    help:"ऊपर मूल भाग, नीचे पहला उपभाग, बाएँ और दाएँ पास के भाग। स्पेस परिचय, I विवरण, C संदर्भ, R पूरा समीकरण। Home शुरुआत, Escape बाहर।"
  };
  const kn = {
    equation:"ಸಮೀಕರಣ", left_side:"ಎಡಭಾಗ", right_side:"ಬಲಭಾಗ", coefficient:"ಸಹಗುಣಕ", variable:"ಚರಾಕ್ಷರ", constant:"ಸ್ಥಿರ ಪದ", operator:"ಕ್ರಿಯೆ", group:"ಆವರಣ", group_multiplier:"ಹೊರಗಿನ ಗುಣಕ", power:"ಘಾತ", base:"ಆಧಾರ", exponent:"ಘಾತಾಂಕ", fraction:"ಭಿನ್ನರಾಶಿ", numerator:"ಅಂಶ", denominator:"ಛೇದ", number:"ಸಂಖ್ಯೆ",
    Equation:"ಸಮ", Add:"ಸಂಕಲನ", Sub:"ವ್ಯವಕಲನ", Mul:"ಗುಣಾಕಾರ", Div:"ಭಾಗಾಕಾರ", Pow:"ಘಾತ", Neg:"ಋಣ", Group:"ಆವರಣ", x:"ಎಕ್ಸ್",
    phrase:{Equation:"{a} ಸಮ {b}",Add:"{a} ಕೂಡಿಸು {b}",Sub:"{a} ಕಳೆ {b}",Mul:"{a} ಗುಣಿಸು {b}",Div:"{a} ಭಾಗಿಸು {b}",Pow:"{a} ಘಾತ {b}",Neg:"ಋಣ {a}",Group:"ಆವರಣ ಪ್ರಾರಂಭ {a} ಆವರಣ ಅಂತ್ಯ"},
    context:(part,parent,i,total)=>parent ? part+". "+parent+" ಎಂಬ ಭಾಗದ "+total+" ಉಪಭಾಗಗಳಲ್ಲಿ ಇದು "+i+" ನೇ ಉಪಭಾಗ." : "ಇದು ಸಂಪೂರ್ಣ ಸಮೀಕರಣ.",
    open:"ಸಮೀಕರಣ ಅನ್ವೇಷಕ.", keys:"ಭಾಷೆ ಬದಲಿಸಲು E ಇಂಗ್ಲಿಷ್, H ಹಿಂದಿ, K ಕನ್ನಡ ಒತ್ತಿ.", leaf:"ಈ ಭಾಗದಲ್ಲಿ ಯಾವುದೇ ಉಪಭಾಗ ಇಲ್ಲ.",
    bounds:["ಇದು ಸಂಪೂರ್ಣ ಸಮೀಕರಣ.","ಇದು ಮೊದಲ ಭಾಗ.","ಇದು ಕೊನೆಯ ಭಾಗ.","ಈ ಹಂತದಲ್ಲಿ ಇದೊಂದೇ ಭಾಗ.","ನೀವು ಸಂಪೂರ್ಣ ಸಮೀಕರಣದಲ್ಲಿದ್ದೀರಿ.","ಅನ್ವೇಷಕ ಮುಚ್ಚಿದೆ."],
    help:"ಮೇಲಿನ ಬಾಣ ಮೂಲ ಭಾಗಕ್ಕೆ, ಕೆಳಗಿನ ಬಾಣ ಮೊದಲ ಉಪಭಾಗಕ್ಕೆ. ಎಡ ಮತ್ತು ಬಲ ಬಾಣ ಪಕ್ಕದ ಭಾಗಕ್ಕೆ. ಸ್ಪೇಸ್ ಪರಿಚಯ, I ವಿವರ, C ಸಂದರ್ಭ, R ಸಂಪೂರ್ಣ ಸಮೀಕರಣ. Home ಆರಂಭಕ್ಕೆ, Escape ಹೊರಗೆ."
  };
  const packs = {"hi-IN":hi,"kn-IN":kn};
  // Noun phrases describe a subtree as one quantity, including when it is
  // used as an operand of a different operation.
  const lessons = {
    "hi-IN": {
      noun:{Add:"({a} और {b} का योग)", Sub:"({a} में से {b} घटाने पर मिली संख्या)", Mul:"({a} और {b} का गुणनफल)", Div:"({a} को {b} से भाग देने पर मिली संख्या)", Pow:"({a} की घात {b})", Neg:"({a} की विपरीत संख्या)", Group:"{a}"},
      action:{Add:"{a} में {b} जोड़ने पर इस भाग का मान मिलता है।", Sub:"यहाँ {a} से शुरू करें और उसमें से {b} घटाएँ।", Mul:"यहाँ {a} और {b} को आपस में गुणा किया जाता है।", Div:"यहाँ {a} को {b} से बाँटा जाता है। भाजक शून्य नहीं हो सकता।", Pow:"आधार {a} है। घातांक {b} बताता है कि आधार की कौन सी घात लेनी है।", Neg:"यह चिह्न {a} का मान उलट देता है। धनात्मक मान ऋणात्मक हो जाता है और ऋणात्मक मान धनात्मक।", Group:"कोष्ठक {a} को एक साथ रखते हैं। बाहर की क्रिया इस पूरे मान पर होती है।", Variable:"एक्स उस संख्या की जगह है जिसका मान हमें खोजना है।", Number:"यहाँ {v} एक निश्चित संख्या है।"},
      grouped:"पहले कोष्ठक के अंदर {inside} का मान लें। फिर उस पूरे मान को {factor} से गुणा करें।",
      whole:"आप पूरे समीकरण पर हैं। बाईं ओर, {left} बराबर का चिह्न बताता है कि इसका मान दाईं ओर के {right} के बराबर है।",
      guide:"बायाँ पक्ष देखने के लिए नीचे का तीर दबाएँ। फिर दायाँ पक्ष देखने के लिए दायाँ तीर दबाएँ। I दबाने पर चुने हुए भाग की व्याख्या सुनेंगे।",
      relation:{Equation:["यह बराबर के चिह्न का बायाँ पक्ष है। इसका मान दाएँ पक्ष के {other} के बराबर है।","यह दायाँ पक्ष है। बाएँ पक्ष का मान इसके बराबर होना चाहिए।"], Add:["इसमें {other} जोड़ा जाता है।","इसे {other} में जोड़ा जाता है।"], Sub:["इसमें से {other} घटाया जाता है।","इसे {other} में से घटाया जाता है।"], Mul:["इसका पूरे {other} से गुणा होता है।","इसका पूरे {other} से गुणा होता है।"], Div:["यह अंश है। इसे {other} से बाँटा जाता है।","यह हर है। {other} को इससे बाँटा जाता है।"], Pow:["यह आधार है। इसकी घात {other} है।","यह {other} का घातांक है।"], Neg:["बाहर का ऋण चिह्न इस भाग का चिह्न बदलता है।"], Group:["यह कोष्ठक के अंदर है। इसका मान बाहर की क्रिया में एक संख्या की तरह इस्तेमाल होता है।"]},
      rootContext:"बराबर का चिह्न समीकरण को दो पक्षों में बाँटता है। दोनों का मान एक होना चाहिए।"
    },
    "kn-IN": {
      noun:{Add:"({a} ಮತ್ತು {b} ಇವುಗಳ ಮೊತ್ತ)", Sub:"({a} ನಿಂದ {b} ಕಳೆದಾಗ ಸಿಗುವ ಸಂಖ್ಯೆ)", Mul:"({a} ಮತ್ತು {b} ಇವುಗಳ ಗುಣಲಬ್ಧ)", Div:"({a} ಅನ್ನು {b} ರಿಂದ ಭಾಗಿಸಿದಾಗ ಸಿಗುವ ಸಂಖ್ಯೆ)", Pow:"({a} ನ {b} ನೇ ಘಾತ)", Neg:"({a} ನ ವಿರುದ್ಧ ಸಂಖ್ಯೆ)", Group:"{a}"},
      action:{Add:"ಇಲ್ಲಿ {a} ಮತ್ತು {b} ಅನ್ನು ಸೇರಿಸಿದಾಗ ಈ ಭಾಗದ ಮೌಲ್ಯ ಸಿಗುತ್ತದೆ.", Sub:"ಇಲ್ಲಿ {a} ನಿಂದ ಪ್ರಾರಂಭಿಸಿ ಅದರಲ್ಲಿ {b} ಅನ್ನು ಕಳೆಯಿರಿ.", Mul:"ಇಲ್ಲಿ {a} ಮತ್ತು {b} ಅನ್ನು ಪರಸ್ಪರ ಗುಣಿಸಬೇಕು.", Div:"ಇಲ್ಲಿ {a} ಅನ್ನು {b} ರಿಂದ ಭಾಗಿಸಬೇಕು. ಭಾಗಿಸುವ ಸಂಖ್ಯೆ ಸೊನ್ನೆಯಾಗಬಾರದು.", Pow:"ಇಲ್ಲಿ ಆಧಾರ {a}. ಅದರ ಘಾತಾಂಕ {b}.", Neg:"ಈ ಚಿಹ್ನೆಯು {a} ನ ಚಿಹ್ನೆಯನ್ನು ಬದಲಿಸುತ್ತದೆ. ಧನ ಸಂಖ್ಯೆ ಋಣವಾಗುತ್ತದೆ, ಋಣ ಸಂಖ್ಯೆ ಧನವಾಗುತ್ತದೆ.", Group:"ಆವರಣವು {a} ಅನ್ನು ಒಟ್ಟಿಗೆ ಇಡುತ್ತದೆ. ಹೊರಗಿನ ಕ್ರಿಯೆಯು ಈ ಇಡೀ ಮೌಲ್ಯಕ್ಕೆ ಅನ್ವಯಿಸುತ್ತದೆ.", Variable:"ಎಕ್ಸ್ ಎಂಬುದು ನಾವು ಕಂಡುಹಿಡಿಯಬೇಕಾದ ಸಂಖ್ಯೆಯನ್ನು ಸೂಚಿಸುತ್ತದೆ.", Number:"ಇಲ್ಲಿ {v} ಒಂದು ನಿಶ್ಚಿತ ಸಂಖ್ಯೆ."},
      grouped:"ಮೊದಲು ಆವರಣದ ಒಳಗಿನ {inside} ಕಂಡುಕೊಳ್ಳಿ. ನಂತರ ಆ ಇಡೀ ಮೌಲ್ಯವನ್ನು {factor} ರಿಂದ ಗುಣಿಸಿ.",
      whole:"ಈಗ ನೀವು ಇಡೀ ಸಮೀಕರಣದಲ್ಲಿದ್ದೀರಿ. ಎಡಭಾಗದಲ್ಲಿ, {left} ಸಮ ಚಿಹ್ನೆಯ ಪ್ರಕಾರ ಈ ಮೌಲ್ಯವು ಬಲಭಾಗದ {right} ಗೆ ಸಮವಾಗಿರಬೇಕು.",
      guide:"ಎಡಭಾಗಕ್ಕೆ ಹೋಗಲು ಕೆಳ ಬಾಣ ಒತ್ತಿ. ಅಲ್ಲಿಂದ ಬಲಭಾಗಕ್ಕೆ ಹೋಗಲು ಬಲ ಬಾಣ ಒತ್ತಿ. ಆಯ್ದ ಭಾಗದ ವಿವರಣೆ ಕೇಳಲು I ಒತ್ತಿ.",
      relation:{Equation:["ಇದು ಸಮ ಚಿಹ್ನೆಯ ಎಡಭಾಗ. ಇದರ ಮೌಲ್ಯವು ಬಲಭಾಗದ {other} ಗೆ ಸಮ.", "ಇದು ಬಲಭಾಗ. ಎಡಭಾಗದ ಮೌಲ್ಯ ಇದಕ್ಕೆ ಸಮವಾಗಿರಬೇಕು."], Add:["ಇದಕ್ಕೆ {other} ಅನ್ನು ಸೇರಿಸಲಾಗುತ್ತದೆ.","ಇದನ್ನು {other} ಗೆ ಸೇರಿಸಲಾಗುತ್ತದೆ."], Sub:["ಇದರಿಂದ {other} ಅನ್ನು ಕಳೆಯಲಾಗುತ್ತದೆ.","ಇದನ್ನು {other} ನಿಂದ ಕಳೆಯಲಾಗುತ್ತದೆ."], Mul:["ಇದನ್ನು {other} ಎಂಬ ಇಡೀ ಮೌಲ್ಯದೊಂದಿಗೆ ಗುಣಿಸಲಾಗುತ್ತದೆ.","ಇದನ್ನು {other} ಎಂಬ ಇಡೀ ಮೌಲ್ಯದೊಂದಿಗೆ ಗುಣಿಸಲಾಗುತ್ತದೆ."], Div:["ಇದು ಅಂಶ. ಇದನ್ನು {other} ರಿಂದ ಭಾಗಿಸಲಾಗುತ್ತದೆ.","ಇದು ಛೇದ. {other} ಅನ್ನು ಇದರಿಂದ ಭಾಗಿಸಲಾಗುತ್ತದೆ."], Pow:["ಇದು ಆಧಾರ. ಇದರ ಘಾತಾಂಕ {other}.","ಇದು {other} ನ ಘಾತಾಂಕ."], Neg:["ಹೊರಗಿನ ಋಣ ಚಿಹ್ನೆಯು ಈ ಭಾಗದ ಚಿಹ್ನೆಯನ್ನು ಬದಲಿಸುತ್ತದೆ."], Group:["ಇದು ಆವರಣದ ಒಳಗಿದೆ. ಇದರ ಮೌಲ್ಯವನ್ನು ಹೊರಗಿನ ಕ್ರಿಯೆಯಲ್ಲಿ ಒಂದೇ ಸಂಖ್ಯೆಯಂತೆ ಬಳಸಲಾಗುತ್ತದೆ."]},
      rootContext:"ಸಮ ಚಿಹ್ನೆಯು ಸಮೀಕರಣವನ್ನು ಎರಡು ಭಾಗಗಳಾಗಿ ವಿಂಗಡಿಸುತ್ತದೆ. ಎರಡೂ ಭಾಗಗಳ ಮೌಲ್ಯ ಸಮವಾಗಿರಬೇಕು."
    }
  };
  const originals = new WeakMap();
  const fill = (pattern, values) => pattern.replace(/\{(\w+)\}/g, (_, key) => values[key]);
  function localize(tree, lang) {
    const p = packs[lang], lesson = lessons[lang];
    function visit(node) {
      if (!originals.has(node)) originals.set(node, Object.fromEntries(["spoken_quick","spoken_detailed","spoken_context"].map(k=>[k,node[k]])));
      const kids = node.children.map(visit);
      if (!p) { Object.assign(node, originals.get(node)); return ""; }
      const [a,b] = kids;
      const name = node.role === "operator" ? p[node.type] : p[node.role];
      const leaf = node.type === "Variable" ? p.x : node.value;
      const phrase = kids.length ? (node.type === "Equation" ? name : fill(lesson.noun[node.type], {a,b})) : String(leaf);
      // Deep expressions can be explored one level at a time.
      const short = phrase.length > 140 ? (p[node.type] || name) : phrase;
      node.spoken_quick = name + (kids.length ? "" : " "+phrase);
      if (node.type === "Equation") {
        node.spoken_detailed = fill(lesson.whole, {left:node.children[0].spoken_detailed, right:b});
        node.spoken_context = lesson.rootContext;
      } else {
        const group = node.type === "Mul" ? node.children.findIndex(n=>n.type === "Group") : -1;
        node.spoken_detailed = group >= 0 ? fill(lesson.grouped,{inside:kids[group],factor:kids[1-group]}) :
          fill(lesson.action[node.type], {a,b,v:leaf});
      }
      node.children.forEach((child,i) => {
        child.spoken_context = fill(lesson.relation[node.type][i], {other:kids[1-i]});
        if (!child.children.length) child.spoken_detailed += " "+child.spoken_context;
      });
      return short;
    }
    visit(tree);
  }
  function opening(tree,lang) {
    const lesson = lessons[lang];
    if (lesson) return tree.spoken_detailed+" "+lesson.guide;
    const [left,right] = tree.children;
    const group = left.type === "Mul" ? left.children.findIndex(n=>n.type === "Group") : -1;
    let explanation = left.spoken_detailed;
    if (group >= 0 && left.children[1-group].value != null) {
      const inner = left.children[group].children[0];
      const factor = left.children[1-group];
      explanation = "Start inside the brackets. "+inner.spoken_detailed+" The whole bracketed value is multiplied by "+(factor.value || factor.spoken_quick)+".";
    }
    return "You are at the whole equation. "+explanation+" The equals sign tells us both sides have the same value. "+(right.value != null ? "Here the right side is "+right.value+"." : right.spoken_detailed)+" Press Down to explore the left side, then Right for the other side. Press I to hear what the selected part does.";
  }
  root.ExplorerLanguage = {localize,packs,opening};
})(globalThis);
