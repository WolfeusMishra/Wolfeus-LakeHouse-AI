"""Short spoken definitions and examples for common vocabulary questions."""
import re

WORDS = {
    "accurate": ("correct and free from errors", "The clock is accurate to the second."),
    "adapt": ("to change something to suit new conditions", "We adapted the lesson for younger readers."),
    "ambiguous": ("open to more than one interpretation", "The note was ambiguous about which door to use."),
    "analyze": ("to examine something closely to understand it", "We analyzed the results to find a pattern."),
    "anticipate": ("to expect something before it happens", "We anticipated heavy traffic and left early."),
    "articulate": ("able to express ideas clearly", "She gave an articulate explanation of the rules."),
    "candid": ("honest and direct", "He gave a candid account of his mistake."),
    "coherent": ("clear and logically connected", "The writer turned her notes into a coherent story."),
    "concise": ("brief while still giving the important details", "His concise reply covered both questions."),
    "consequence": ("a result of an action or event", "One consequence of the rain was a delayed match."),
    "contrast": ("a noticeable difference between things", "The bright wall creates a contrast with the dark floor."),
    "credible": ("believable or worthy of trust", "The report cites a credible source."),
    "deduce": ("to reach a conclusion using evidence", "From the wet footprints, I deduced that someone had come inside."),
    "diligent": ("careful and steady in your work", "The diligent student checked each calculation."),
    "empathy": ("the ability to understand another person's feelings", "She showed empathy by listening to her upset friend."),
    "ephemeral": ("lasting only a short time", "The rainbow was beautiful but ephemeral."),
    "evaluate": ("to judge the quality or value of something", "We evaluated the plan before approving it."),
    "evidence": ("information that helps establish whether a claim is true", "The photographs provided evidence of the damage."),
    "infer": ("to draw a conclusion from clues", "We inferred from the empty chairs that the meeting had ended."),
    "meticulous": ("very careful about small details", "The tailor was meticulous when measuring the fabric."),
    "novel": ("new or original, or a long work of fiction", "She found a novel way to reuse the boxes."),
    "optimistic": ("hopeful about what will happen", "We are optimistic about the team's chances."),
    "precise": ("exact and clearly stated", "The map gives the precise location of the bridge."),
    "prudent": ("careful about making decisions and avoiding risks", "It was prudent to save money for repairs."),
    "reliable": ("able to be trusted to work well or give correct information", "This train is a reliable way to get to work."),
    "resilient": ("able to recover after difficulty", "The resilient team recovered quickly after the defeat."),
    "serendipity": ("the chance discovery of something pleasant or useful", "Finding an old friend at the station was pure serendipity."),
    "skeptical": ("doubtful and wanting evidence before believing something", "She was skeptical of the sales pitch."),
    "subtle": ("difficult to notice or understand immediately", "There was a subtle change in his tone."),
    "ubiquitous": ("present almost everywhere", "Smartphones are ubiquitous in many cities."),
    "verify": ("to check that something is true or correct", "I verified the address before sending the parcel."),
    "versatile": ("useful in many different situations", "A versatile jacket works in both warm and cool weather."),
}


def define(question):
    text = question.casefold().strip().rstrip("?!., ")
    text = re.sub(r"^(?:hey )?lyra[, ]+", "", text)
    match = re.fullmatch(
        r"(?:define |what does |what is the meaning of |what's the meaning of |"
        r"meaning of |explain |what is |what's |use |give me a sentence with )"
        r"(?:the word )?['\"“]?([a-z]+)['\"”]?(?: mean| in a sentence| with an example)?", text
    )
    if not match or match[1] not in WORDS:
        return None
    word = match[1]
    definition, example = WORDS[word]
    if text.startswith(("use ", "give me a sentence")):
        return example
    return f"{word.capitalize()} means {definition}. For example, {example[0].lower() + example[1:]}"
