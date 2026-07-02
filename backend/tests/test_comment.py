"""Unit tests for domain.comment: pure validation logic, no I/O."""

from datetime import datetime

import pytest

from domain.comment import (
    NAME_MAX_LENGTH,
    TEXT_MAX_LENGTH,
    Comment,
    CommentValidationError,
    new_comment,
    validate_comment_input,
)


class TestValidateCommentInputValidCases:
    def test_given_valid_input_when_validated_then_returns_normalized_tuple(self) -> None:
        name, stars, text = validate_comment_input("  Ana  ", 5, "  Ótima palestra!  ")

        assert name == "Ana"
        assert stars == 5
        assert text == "Ótima palestra!"

    @pytest.mark.parametrize("stars", [1, 2, 3, 4, 5])
    def test_given_boundary_stars_when_validated_then_accepted(self, stars: int) -> None:
        _, clean_stars, _ = validate_comment_input("Ana", stars, "texto")

        assert clean_stars == stars

    def test_given_name_with_internal_whitespace_when_validated_then_preserved(self) -> None:
        name, _, _ = validate_comment_input("  Ana Maria  ", 5, "texto")

        assert name == "Ana Maria"

    def test_given_name_at_max_length_when_validated_then_accepted(self) -> None:
        name = "a" * NAME_MAX_LENGTH

        clean_name, _, _ = validate_comment_input(name, 3, "texto")

        assert clean_name == name

    def test_given_text_at_max_length_when_validated_then_accepted(self) -> None:
        text = "a" * TEXT_MAX_LENGTH

        _, _, clean_text = validate_comment_input("Ana", 3, text)

        assert clean_text == text


class TestValidateCommentInputInvalidCases:
    @pytest.mark.parametrize(
        ("name", "stars", "text", "expected_error_substring"),
        [
            ("", 3, "texto", "name is required"),
            ("   ", 3, "texto", "name is required"),
            (None, 3, "texto", "name is required"),
            ("a" * (NAME_MAX_LENGTH + 1), 3, "texto", "name must be at most"),
            ("Ana", 0, "texto", "stars must be between"),
            ("Ana", 6, "texto", "stars must be between"),
            ("Ana", -1, "texto", "stars must be between"),
            ("Ana", 3.5, "texto", "stars must be an integer"),
            ("Ana", "5", "texto", "stars must be an integer"),
            ("Ana", True, "texto", "stars must be an integer"),
            ("Ana", None, "texto", "stars must be an integer"),
            ("Ana", 3, "", "text is required"),
            ("Ana", 3, "   ", "text is required"),
            ("Ana", 3, None, "text is required"),
            ("Ana", 3, "a" * (TEXT_MAX_LENGTH + 1), "text must be at most"),
        ],
    )
    def test_given_invalid_input_when_validated_then_raises_with_expected_error(
        self, name: object, stars: object, text: object, expected_error_substring: str
    ) -> None:
        with pytest.raises(CommentValidationError) as exc_info:
            validate_comment_input(name, stars, text)

        assert expected_error_substring in str(exc_info.value)

    def test_given_multiple_invalid_fields_when_validated_then_all_errors_reported(self) -> None:
        with pytest.raises(CommentValidationError) as exc_info:
            validate_comment_input("", 0, "")

        assert len(exc_info.value.errors) == 3


class TestNewComment:
    def test_given_valid_input_when_created_then_returns_comment_with_id_and_timestamp(
        self,
    ) -> None:
        comment = new_comment("Ana", 5, "Muito bom!")

        assert isinstance(comment, Comment)
        assert comment.name == "Ana"
        assert comment.stars == 5
        assert comment.text == "Muito bom!"
        assert comment.comment_id
        assert comment.created_at

    def test_given_invalid_input_when_created_then_raises_before_generating_id(self) -> None:
        with pytest.raises(CommentValidationError):
            new_comment("", 0, "")

    def test_given_two_calls_when_created_then_ids_are_unique(self) -> None:
        first = new_comment("Ana", 5, "Muito bom!")
        second = new_comment("Ana", 5, "Muito bom!")

        assert first.comment_id != second.comment_id

    def test_given_valid_input_when_created_then_created_at_is_valid_iso8601(self) -> None:
        comment = new_comment("Ana", 5, "Muito bom!")

        datetime.fromisoformat(comment.created_at)
