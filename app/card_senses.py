"""Concise offline English definitions for the word card. No network or model calls."""
import re
import lexicon

_POS = {
    'n':'noun', 'noun':'noun', 'v':'verb', 'vi':'verb', 'vt':'verb', 'verb':'verb',
    'a':'adjective', 's':'adjective', 'adj':'adjective', 'adjective':'adjective',
    'r':'adverb', 'adv':'adverb', 'adverb':'adverb', 'prep':'preposition',
    'conj':'conjunction', 'pron':'pronoun', 'art':'article', 'aux':'auxiliary',
    'det':'determiner', 'abbr':'abbreviation', 'int':'interjection',
}
_HEAD = re.compile(r'^('+'|'.join(sorted(_POS,key=len,reverse=True))+r')\.?\s+',re.I)
# A few function words are recorded by older dictionaries primarily as
# abbreviations, letters or archaic verb forms. Prefer their modern uses.
_BASIC = {
    'the':('article','used to refer to a particular person or thing already known to the reader or listener'),
    'a':('article','used before a singular noun to refer to one unspecified person or thing'),
    'an':('article','the form of “a” used before a vowel sound'),
    'i':('pronoun','used by the speaker or writer to refer to themselves'),
    'you':('pronoun','the person or people being spoken or written to'),
    'it':('pronoun','used to refer to a thing, situation or idea already mentioned'),
    'in':('preposition','inside a place, within a period of time, or involved in a situation'),
    'on':('preposition','touching a surface, relating to a subject, or taking place on a particular day'),
    'at':('preposition','used to indicate a particular place, point in time, or target'),
    'of':('preposition','used to show a connection, such as a part, a quality, or ownership'),
    'to':('preposition','used to indicate a destination, a recipient, or the end of a range'),
    'for':('preposition','used to indicate a purpose, a recipient, or a length of time'),
    'and':('conjunction','used to link words, phrases or statements'),
    'or':('conjunction','used to introduce another possibility or choice'),
    'but':('conjunction','used to introduce a contrast or an exception'),
    'as':('conjunction','used to express time, reason or comparison'),
    'by':('preposition','used to identify who does something, how it is done, or a deadline'),
    'out':('adverb','away from the inside of something, or no longer in a place or state'),
    'with':('preposition','together with someone or something, or using something'),
    'from':('preposition','used to indicate the origin or starting point of something'),
    'would':('auxiliary','used to describe a possible situation, a past habit, or the future viewed from the past'),
    'that':('determiner','used to point out a person or thing, or to introduce a statement'),
    'this':('determiner','used to refer to someone or something nearby or just mentioned'),
    'these':('determiner','the plural of “this”, referring to people or things nearby or just mentioned'),
    'those':('determiner','the plural of “that”, referring to particular people or things'),
    'what':('pronoun','used to ask for information, or to refer to the thing that someone means'),
    'which':('pronoun','used to ask about a choice or to give more information about something'),
    'who':('pronoun','used to ask about a person or introduce information about them'),
    'they':('pronoun','people or things already mentioned, or a person whose gender is unknown or unspecified'),
    'he':('pronoun','a male person already mentioned or known to the listener'),
    'she':('pronoun','a female person already mentioned or known to the listener'),
    'we':('pronoun','the speaker or writer together with one or more other people'),
    'their':('determiner','belonging or relating to the people or person just mentioned'),
    'his':('determiner','belonging or relating to a male person'),
    'her':('pronoun','used to refer to a female person as an object, or to something belonging to her'),
    'our':('determiner','belonging or relating to the speaker and others in the same group'),
    'more':('determiner','a greater amount, number or degree'),
    'about':('preposition','on the subject of someone or something'),
    'just':('adverb','only, exactly, or a very short time ago'),
    'well':('adverb','in a good or satisfactory way'),
    'now':('adverb','at the present time or at this point in a story'),
    'very':('adverb','to a high degree'),
    'can':('modal verb','used to express ability, permission or possibility'),
    'will':('modal verb','used to express a future event, an intention or a prediction'),
    'could':('modal verb','used to express a possibility, past ability or polite request'),
    'may':('modal verb','used to express possibility or permission'),
    'might':('modal verb','used to suggest that something is possible'),
    'should':('modal verb','used to give advice or say what is expected'),
    'uh':('interjection','a sound made while pausing or thinking about what to say next'),
    'um':('interjection','a sound used to fill a pause while thinking or hesitating'),
    'ceasefire':('noun','an agreement to stop fighting, often for a limited time'),
    'ceasefires':('plural noun','agreements to stop fighting, often for a limited time'),
    'cyber':('adjective','relating to computers, digital networks or the internet'),
    'lab-grown':('adjective','produced under controlled conditions in a laboratory'),
    'reuters':('proper noun','an international news agency'),
    'kyiv':('proper noun','the capital of Ukraine'),
    'russia':('proper noun','a country in eastern Europe and northern Asia'),
    'born':('verb','brought into the world at birth'),
    'bbc':('abbreviation','British Broadcasting Corporation'),
}
_FORM = re.compile(r'([a-zA-Z-]+)的(过去式和过去分词|过去式|过去分词|现在分词|第三人称单数|复数)')
_FORMS = {'过去式和过去分词':'past tense and past participle','过去式':'past tense',
          '过去分词':'past participle','现在分词':'present participle',
          '第三人称单数':'third-person singular','复数':'plural'}


def contraction(key):
    if key=="let's":return 'let us'
    if key=="i'm":return 'I am'
    if key=="won't":return 'will not'
    if key=="can't":return 'cannot'
    if key=="shan't":return 'shall not'
    if key.endswith("n't") and key[:-3] in ('do','did','does','would','could','should','is','are','was','were','have','has','had','must','might','need'):
        return key[:-3]+' not'
    first,_,suffix=key.partition("'")
    if first not in ('i','we','you','they','he','she','what','who','that','there','it','where','when','how','why','here'):return ''
    first='I' if first=='i' else first
    alternatives={'re':['are'],'ve':['have'],'ll':['will'],'s':['is','has'],'d':['would','had']}
    return ' or '.join(first+' '+v for v in alternatives.get(suffix,[]))

def describe(term,entry):
    """Use the surface form for pronunciation. Never substitute the lemma's IPA."""
    key=lexicon.key(term)
    row=lexicon.raw(key)
    ipa=(row[3] if row else '').strip(' /').replace('ә','ə').replace(':','ː').replace("'",'ˈ')
    zh=(row[1] if row else '') or (entry or {}).get('zh','')
    lemma=(entry or {}).get('lemma','')
    form=_FORM.search(zh)
    if form:
        label=_FORMS[form[2]]+' of '+form[1]
        prefer='noun' if form[2]=='复数' else 'verb'
    else:
        label=('原形  '+lemma) if lemma and lemma!=key else ''
        tag=_HEAD.match(zh.strip())
        prefer=_POS[tag[1].lower()] if tag else ''
    senses=[]
    seen=set()
    def add(pos,text):
        text=' '.join(text.split())
        if not text or re.search(r'[\u3400-\u9fff]',text) or not re.search('[a-zA-Z]',text):return
        ident=text.casefold().strip(' .')
        if ident in seen:return
        seen.add(ident)
        senses.append((pos,text))
    expanded=contraction(key)
    if expanded:
        return ipa,'',[('contraction','short for '+expanded)]
    if key in ('am','is','are','was','were','be','being','been'):
        add('verb','to exist, or to have a particular quality, identity or state')
        add('auxiliary','used with a participle to form continuous tenses or the passive voice')
        prefer='verb'
    if key in ('know','knows','knew','knowing','known'):
        add('verb','to be aware of a fact or have information about something')
        prefer='verb'
    if key in _BASIC:
        add(*_BASIC[key])
        if key=='to':add('infinitive marker','used before the base form of a verb, as in “to learn”')
        return ipa,label,senses
    duration=re.fullmatch(r'(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)-(day|week|year|month|hour|minute)',key)
    if duration:
        n,unit=duration.groups()
        add('adjective','lasting '+n+' '+unit+('' if n in ('1','one') else 's'))
    for source in ((row[2] if row else ''),(entry or {}).get('en','')):
        for text in source.splitlines():
            text=text.strip()
            match=_HEAD.match(text)
            pos=_POS[match[1].lower()] if match else ''
            if match:text=text[match.end():]
            # Strip appended examples while keeping the unabridged entry in the dictionary.
            text=re.split(r';\s*["“]',text,1)[0].strip(' ;')
            if re.match(r'^(?:[ivt]\.\s+|see\s+\w+\.?$|imp\.\s|pl\.\s)',text,re.I):continue
            if prefer=='verb' and form and pos=='noun':continue
            if key in ('know','knows','knew','knowing','known') and text.startswith('be cognizant or aware of a fact'):continue
            add(pos,text)
    if prefer:senses.sort(key=lambda r:r[0]!=prefer)
    return ipa,label,senses
