import unittest
from conversation_analysis import analyze_message, contextual_reply, summarize_messages

class ConversationTests(unittest.TestCase):
    def test_real_tactical_messages_do_not_trigger_banter(self):
        for text in ('1 more ramp', '1 a site', '1ramp', 'lets go outside?', 'they are rushing lobby', 'every round'):
            with self.subTest(text=text):
                self.assertEqual(contextual_reply(text, 'en'), '')
                self.assertTrue(analyze_message(text)['tactical'])

    def test_quiet_requests_are_silent(self):
        for text in ('muted', 'stfu', 'sus', 'stop talking', 'тихо'):
            self.assertEqual(contextual_reply(text), '')
            self.assertEqual(analyze_message(text)['reaction'], 'negative')

    def test_unknown_location_and_drop_do_not_claim_actions(self):
        self.assertIn(contextual_reply('bomba nerede'), ('Doğrulanmış konum bilgim yok.', 'Şu an görünen yok, emin değilim.'))
        drop = contextual_reply('drop me', 'en')
        self.assertIn(drop, ('Can someone spare a weapon?', "If I have spare cash I'll drop, no promises."))
        self.assertNotIn('dropped', drop.lower())  # yapılmamış eylem iddiası yok

    def test_support_is_not_roasted(self):
        self.assertEqual(analyze_message('nt')['reaction'], 'supportive')
        self.assertEqual(analyze_message('helal')['reaction'], 'positive')
        self.assertEqual(analyze_message('lol')['reaction'], 'neutral')

    def test_summary_excludes_generated_and_legacy_rows(self):
        result = summarize_messages([{'user': '[Kill: enemy]', 'bot': 'nice'}, {'user': 'legacy'}, {'incoming_text': 'muted'}, {'incoming_text': '1ramp'}])
        self.assertEqual(result['total'], 2)
        self.assertEqual(result['intents'], {'quiet_request': 1, 'tactical_info': 1})

if __name__ == '__main__':
    unittest.main()
