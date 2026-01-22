package main

import (
	"encoding/json"
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

// OptimizedProposal represents an optimized transportation proposal from Org4
type OptimizedProposal struct {
	ID                    string  `json:"id"`
	ItemToSend            string  `json:"itemToSend"`
	Source                string  `json:"source"`
	Destination           string  `json:"destination"`
	Priority              string  `json:"priority"`
	LastDateOfDespatch    string  `json:"lastDateOfDespatch"`
	Status                string  `json:"status"` // PROPOSAL
	VehiclesRequired      int     `json:"vehiclesRequired"`
	ProposedBy            string  `json:"proposedBy"` // Org4
	OptimizationID        string  `json:"optimizationId"`
	ConvoyID              string  `json:"convoyId"`
	DistanceKm            float64 `json:"distanceKm"`
	ConsolidatedRequests  int     `json:"consolidatedRequests"`
	DistanceSavedPercent  float64 `json:"distanceSavedPercent"`
	MovementsSavedPercent float64 `json:"movementsSavedPercent"`
}

// OptimizedProposalContract provides functions for managing optimized proposals
type OptimizedProposalContract struct {
	contractapi.Contract
}

// SubmitOptimizedProposal allows Org4 to submit optimized transportation proposals
func (s *OptimizedProposalContract) SubmitOptimizedProposal(ctx contractapi.TransactionContextInterface, id string, itemToSend string, source string, destination string, priority string, lastDateOfDespatch string, vehiclesRequired int, optimizationID string, convoyID string, distanceKm float64, consolidatedRequests int, distanceSavedPercent float64, movementsSavedPercent float64) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Create the optimized proposal
	proposal := OptimizedProposal{
		ID:                    id,
		ItemToSend:            itemToSend,
		Source:                source,
		Destination:           destination,
		Priority:              priority,
		LastDateOfDespatch:    lastDateOfDespatch,
		Status:                "PROPOSAL",
		VehiclesRequired:      vehiclesRequired,
		ProposedBy:            mspID,
		OptimizationID:        optimizationID,
		ConvoyID:              convoyID,
		DistanceKm:            distanceKm,
		ConsolidatedRequests:  consolidatedRequests,
		DistanceSavedPercent:  distanceSavedPercent,
		MovementsSavedPercent: movementsSavedPercent,
	}

	proposalJSON, err := json.Marshal(proposal)
	if err != nil {
		return fmt.Errorf("failed to marshal proposal: %s", err.Error())
	}

	// Save proposal to the ledger
	err = ctx.GetStub().PutState(id, proposalJSON)
	if err != nil {
		return fmt.Errorf("failed to put proposal to world state: %s", err.Error())
	}

	return nil
}

// GetOptimizedProposal retrieves an optimized proposal by ID
func (s *OptimizedProposalContract) GetOptimizedProposal(ctx contractapi.TransactionContextInterface, id string) (*OptimizedProposal, error) {
	proposalJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return nil, fmt.Errorf("failed to read from world state: %s", err.Error())
	}

	if proposalJSON == nil {
		return nil, fmt.Errorf("proposal %s does not exist", id)
	}

	var proposal OptimizedProposal
	err = json.Unmarshal(proposalJSON, &proposal)
	if err != nil {
		return nil, fmt.Errorf("failed to unmarshal proposal: %s", err.Error())
	}

	return &proposal, nil
}

// GetAllOptimizedProposals retrieves all optimized proposals
func (s *OptimizedProposalContract) GetAllOptimizedProposals(ctx contractapi.TransactionContextInterface) ([]*OptimizedProposal, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, fmt.Errorf("failed to get state by range: %s", err.Error())
	}
	defer resultsIterator.Close()

	var proposals []*OptimizedProposal
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, fmt.Errorf("failed to iterate: %s", err.Error())
		}

		var proposal OptimizedProposal
		err = json.Unmarshal(queryResponse.Value, &proposal)
		if err != nil {
			continue // Skip invalid entries
		}

		proposals = append(proposals, &proposal)
	}

	return proposals, nil
}

// ApproveProposal allows Org1, Org2, or Org3 to approve an optimized proposal
func (s *OptimizedProposalContract) ApproveProposal(ctx contractapi.TransactionContextInterface, id string) error {
	// Get the MSP ID of the approver
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org1MSP, Org2MSP, and Org3MSP to approve
	if mspID != "Org1MSP" && mspID != "Org2MSP" && mspID != "Org3MSP" {
		return fmt.Errorf("organization %s is not authorized to approve proposals", mspID)
	}

	// Get the proposal
	proposal, err := s.GetOptimizedProposal(ctx, id)
	if err != nil {
		return err
	}

	// Update status to APPROVED
	proposal.Status = "APPROVED"

	proposalJSON, err := json.Marshal(proposal)
	if err != nil {
		return fmt.Errorf("failed to marshal proposal: %s", err.Error())
	}

	err = ctx.GetStub().PutState(id, proposalJSON)
	if err != nil {
		return fmt.Errorf("failed to update proposal: %s", err.Error())
	}

	return nil
}

func main() {
	chaincode, err := contractapi.NewChaincode(&OptimizedProposalContract{})
	if err != nil {
		fmt.Printf("Error creating optimized proposal chaincode: %s", err.Error())
		return
	}

	if err := chaincode.Start(); err != nil {
		fmt.Printf("Error starting optimized proposal chaincode: %s", err.Error())
	}
}
