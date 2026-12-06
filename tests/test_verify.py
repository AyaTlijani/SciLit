from scilit.generation.verify import check, names_in, numbers, quoted


def test_claim_numbers():
    assert numbers("LoRA reduces trainable parameters 10,000x and GPU memory 3x") >= {"3"}
    assert numbers("accuracy rises to 92.5% on SQuAD") == {"92.5"}
    assert numbers("we use 3 seeds since 2019") == set()                    # small counts and years skipped


def test_number_mismatch_is_caught_before_the_model():
    status, info = check("The model reaches 95% accuracy.", ["The model reaches 91% accuracy."], set(), set(), "quote")
    assert status == "number_mismatch" and info["numbers_missing"] == ["95"]


def test_missing_source_and_wrong_author():
    assert check("Anything.", None, set(), set(), "quote")[0] == "not_found"
    status, _ = check("Smith et al. show gains.", ["We show gains."], {"hu"}, {"hu", "smith"}, "quote")
    assert status == "misattributed"
    assert names_in("Hu et al. propose LoRA.", {"hu"}) == {"hu"}


def test_quote_verifier_is_word_for_word():
    src = ["LoRA performs on par with full fine-tuning."]
    assert quoted(src, "LoRA performs on par with full fine-tuning")
    assert not quoted(src, "LoRA outperforms full fine-tuning")
