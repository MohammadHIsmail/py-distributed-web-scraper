from scraper.graph.merge_check import score


def test_score_counts_verdicts_and_precision(tmp_path):
    path = tmp_path / 'check.csv'
    path.write_text(
        'left_name,right_name,type,rule,source_url,verdict,note\n'
        'MIT License,MIT,License,key,u,ok,\n'
        'tools,tool,Keyword,loose,u,OK,\n'
        'a,b,Keyword,loose,u,wrong,different things\n'
        'c,d,Keyword,loose,u,,\n',
        encoding='utf-8',
    )
    assert score(path) == {'rows': 4, 'ok': 2, 'wrong': 1, 'unmarked': 1, 'precision': 0.667}
